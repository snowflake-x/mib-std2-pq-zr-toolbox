package pq.offroad;

import java.io.BufferedOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import de.vw.mib.datapool.ModelDatapool;
import org.dsi.ifc.base.DSIBase;
import org.dsi.ifc.carvehiclestates.*;
import org.dsi.ifc.carkombi.BCViewOptions;
import org.dsi.ifc.global.CarBCTemperature;
import org.osgi.framework.BundleContext;
import org.osgi.framework.ServiceReference;

final class Recorder {
    private static final String[] SERVICES = {
        "org.dsi.ifc.carvehiclestates.DSICarVehicleStates",
        "org.dsi.ifc.carkombi.DSICarKombi",
        "de.vw.mib.datapool.ModelDatapool"
    };
    private static final int[][] ATTRS = { {12, 14, 16, 17}, {4, 63, 64} };
    private static final int MAX_BYTES = 24 * 1024 * 1024;
    private static final int STATUS = 0, DYNAMIC = 1, LIMITS = 2, TEMP = 3, OPTIONS = 4, MODEL = 5;

    private final BufferedOutputStream[] files = new BufferedOutputStream[6];
    private final ServiceReference[] refs = new ServiceReference[3];
    private final Object[] services = new Object[3];
    private final Signals listener = new Signals();
    private final Signals.Event event = new Signals.Event();
    private final StringBuffer row = new StringBuffer(1536);
    private int bytes, frames, valid, nulls, limits, models;
    private int firstAngle, nonzeroPower, nonzeroBoost, validLimits, nonzeroMaxPower, nonzeroMaxBoost;
    private boolean modelError, angleChanged;

    private void open(File dir, int index, String name, String header) throws IOException {
        files[index] = new BufferedOutputStream(new FileOutputStream(new File(dir, name)), 4096);
        line(index, header);
    }

    private void line(int index, String value) throws IOException {
        byte[] data = value.getBytes("ISO-8859-1");
        files[index].write(data);
        if (!value.endsWith("\n")) files[index].write('\n');
        bytes += data.length + 1;
    }

    private String stats(String reason) {
        return new StringBuffer().append(reason).append(" frames14=").append(frames)
            .append(" valid14=").append(valid).append(" limits17=").append(limits)
            .append(" model=").append(models).append(" null=").append(nulls)
            .append(" dropped=").append(listener.dropped).toString();
    }

    // A valid event may still contain unsupported fields. Keep their raw counts
    // separate from options.csv and from the display's own validity decisions.
    private void countDynamic(DynamicVehicleInfoHighFrequent v) {
        if (valid == 0) firstAngle = v.wheelAngle;
        if (v.wheelAngle != firstAngle) angleChanged = true;
        if (v.currentOutputPower != 0) nonzeroPower++;
        if (v.absChargingAirPressure != 0) nonzeroBoost++;
        valid++;
    }

    private String summary(String reason) {
        StringBuffer result = new StringBuffer(stats(reason));
        if (valid == 0) result.append("\nNo valid DSI 14 samples");
        else {
            result.append("\nWheel changed: ").append(angleChanged ? "yes" : "no");
            result.append("\nNonzero power/boost: ").append(nonzeroPower).append('/').append(nonzeroBoost);
        }
        if (validLimits == 0) result.append("\nNo valid DSI 17 samples");
        else result.append("\nNonzero max kW/boost: ").append(nonzeroMaxPower)
                .append('/').append(nonzeroMaxBoost).append(" of ").append(validLimits);
        return result.toString();
    }

    private void bind(BundleContext context) throws IOException {
        for (int i = 0; i < SERVICES.length; i++) {
            if (services[i] != null) continue;
            try {
                if (i < ATTRS.length) {
                    // getServiceReference(name) may choose a random device on this HMI.
                    ServiceReference[] all = context.getServiceReferences(SERVICES[i], null);
                    for (int n = 0; all != null && n < all.length; n++) {
                        Object instance = all[n].getProperty(DSIBase.DEVICE_INSTANCE);
                        if (instance instanceof Integer && ((Integer)instance).intValue() == 0) {
                            refs[i] = all[n];
                            break;
                        }
                    }
                } else {
                    refs[i] = context.getServiceReference(SERVICES[i]);
                }
                if (refs[i] == null) continue;
                services[i] = context.getService(refs[i]);
                if (services[i] == null) {
                    release(context, i);
                    continue;
                }
                if (i < ATTRS.length) ((DSIBase)services[i]).setNotification(ATTRS[i], listener);
            } catch (Throwable error) {
                line(STATUS, new StringBuffer("bind failed ").append(SERVICES[i]).append(' ')
                        .append(error.getClass().getName()).toString());
                release(context, i);
                continue;
            }
            line(STATUS, new StringBuffer("bound ").append(SERVICES[i]).toString());
        }
    }

    private void release(BundleContext context, int i) {
        if (services[i] != null && i < ATTRS.length) {
            try { ((DSIBase)services[i]).clearNotification(ATTRS[i], listener); }
            catch (Throwable ignored) {}
        }
        if (refs[i] != null) {
            try { context.ungetService(refs[i]); } catch (Throwable ignored) {}
        }
        services[i] = null;
        refs[i] = null;
    }

    private void drain() throws IOException {
        // Bound work per pass even if the producer outruns a slow SD card.
        for (int n = 0; n < 256 && bytes < MAX_BYTES && listener.poll(event); n++) {
            row.setLength(0);
            row.append(event.time).append(',').append(event.flag);
            if (event.data == null) {
                if (event.attr < 0) row.append(" asyncException");
                else {
                    nulls++;
                    row.append(" null attr=").append(event.attr);
                }
                line(STATUS, row.toString());
            } else if (event.attr == 14) {
                DynamicVehicleInfoHighFrequent v = (DynamicVehicleInfoHighFrequent)event.data;
                Frames.dynamic(row, v);
                line(DYNAMIC, row.toString());
                frames++;
                if (event.flag == 1) countDynamic(v);
            } else if (event.attr == 17) {
                SemiStaticVehicleData v = (SemiStaticVehicleData)event.data;
                Frames.limits(row, v);
                line(LIMITS, row.toString());
                limits++;
                if (event.flag == 1) {
                    validLimits++;
                    if (v.maxOutputPower != 0) nonzeroMaxPower++;
                    if (v.maxChargingAirPressure != 0) nonzeroMaxBoost++;
                }
            } else if (event.attr == 63 || event.attr == 64) {
                Frames.temperature(row, event.attr, (CarBCTemperature)event.data);
                line(TEMP, row.toString());
            } else {
                String key = row.append(',').append(event.attr).append(',').toString();
                row.setLength(0);
                if (event.attr == 12) Frames.options(row, key, (DynamicVehicleInfoHighFrequentViewOptions)event.data);
                if (event.attr == 16) Frames.options(row, key, (SemiStaticDataViewOptions)event.data);
                if (event.attr == 4) Frames.options(row, key, (BCViewOptions)event.data);
                line(OPTIONS, row.toString());
            }
        }
    }

    private void snapshot() throws IOException {
        if (services[2] == null) return;
        row.setLength(0);
        row.append(System.currentTimeMillis());
        try {
            Frames.model(row, (ModelDatapool)services[2]);
        } catch (Throwable error) {
            if (!modelError) line(STATUS, new StringBuffer("model failed ").append(error.getClass().getName()).toString());
            modelError = true;
            return;
        }
        line(MODEL, row.toString());
        models++;
    }

    String capture(File dir, BundleContext context, Activator owner) throws Exception {
        File armed = new File(dir, "ARMED");
        File stop = new File(dir, "STOP");
        try {
            open(dir, STATUS, "status.txt", "P0478T PQ offroad v1. Null callbacks are not samples.");
            open(dir, DYNAMIC, "dynamic.csv", Frames.DYNAMIC);
            open(dir, LIMITS, "limits.csv", Frames.LIMITS);
            open(dir, TEMP, "temperatures.csv", "time_ms,flag,source,state,temperatureValue,temperatureUnit");
            open(dir, OPTIONS, "options.csv", "time_ms,flag,attribute,field,state,reason");
            open(dir, MODEL, "model.csv", Frames.MODEL);
            String reason = "timeout";
            // Limit by ticks as well as wall time. The HMI clock can jump at GPS sync.
            long elapsed = 0, previous = System.currentTimeMillis();
            for (int tick = 0; tick < 4500 && elapsed < 900000; tick++) {
                if (owner.stopping || stop.isFile()) { reason = "stop"; break; }
                if (!armed.isFile()) throw new IOException();
                if (bytes >= MAX_BYTES) { reason = "size"; break; }
                if (tick % 10 == 0) bind(context);
                drain();
                snapshot();
                if (tick % 50 == 0) line(STATUS, stats(Long.toString(System.currentTimeMillis())));
                if (tick % 5 == 0) {
                    for (int i = 0; i < files.length; i++) files[i].flush();
                }
                Thread.sleep(200);
                long now = System.currentTimeMillis();
                long delta = now - previous;
                elapsed += delta < 0 || delta > 30000 ? 200 : delta;
                previous = now;
            }
            listener.closeQueue();
            drain();
            String result = summary(reason);
            line(STATUS, result);
            return result;
        } finally {
            listener.closeQueue();
            for (int i = 0; i < refs.length; i++) release(context, i);
            IOException failure = null;
            for (int i = 0; i < files.length; i++) {
                if (files[i] == null) continue;
                try { files[i].close(); }
                catch (IOException error) { failure = error; }
            }
            if (failure != null) throw failure;
        }
    }
}
