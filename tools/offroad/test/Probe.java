package pq.offroad;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import de.vw.mib.datapool.ModelDatapool;
import org.dsi.ifc.base.DSIBase;
import org.dsi.ifc.carvehiclestates.*;
import org.dsi.ifc.carkombi.*;
import org.dsi.ifc.global.*;
import org.osgi.framework.*;

/** Desktop only. Exercise the deployed classes with P0478T interfaces and objects. */
public final class Probe {
    private static int cleared, released;
    private static final Map<Object,Object> services = new IdentityHashMap<>();
    private static final Map<String,ServiceReference> refs = new HashMap<>();

    private static <T> T proxy(Class<T> type, InvocationHandler handler) {
        return type.cast(Proxy.newProxyInstance(Probe.class.getClassLoader(), new Class<?>[] {type}, handler));
    }

    private static void service(Class<?> type, Object obj) {
        ServiceReference ref = proxy(ServiceReference.class, (p,m,a) ->
            m.getName().equals("getProperty") && "DEVICE_INSTANCE".equals(a[0]) ? 0 : null);
        refs.put(type.getName(), ref);
        services.put(ref, obj);
    }

    static void feed(Signals s) {
        s.updateDynamicVehicleInfoHighFrequent(null, 2);
        DynamicVehicleInfoHighFrequentViewOptions o = new DynamicVehicleInfoHighFrequentViewOptions();
        o.wheelAngle = new CarViewOption(2,0);
        o.currentOutputPower = new CarViewOption(1,7);
        s.updateDynamicVehicleInfoHighFrequentViewOptions(o, 1);
        s.updateDynamicVehicleInfoHighFrequent(new DynamicVehicleInfoHighFrequent(), 1);
        DynamicVehicleInfoHighFrequent v = new DynamicVehicleInfoHighFrequent();
        v.wheelAngle = -150;
        v.currentOutputPower = 75.8f;
        v.absChargingAirPressure = 1.25f;
        v.vehicleSpeed = new CarBCSpeed(1, 40.5f, 0);
        v.espWheelVelocityRearRight = 3.5f;
        s.updateDynamicVehicleInfoHighFrequent(v, 1);
        s.updateDynamicVehicleInfoHighFrequent(new DynamicVehicleInfoHighFrequent(), 2);
        s.updateSemiStaticVehicleDataViewOptions(new SemiStaticDataViewOptions(), 1);
        s.updateSemiStaticVehicleData(new SemiStaticVehicleData(), 1);
        s.updateVINData("UNRELATED", 1);
    }

    static DSIBase dsi(boolean vehicle) {
        return proxy(DSIBase.class, (p,m,a) -> {
            if (!Arrays.equals((int[])a[0], vehicle ? new int[]{12,14,16,17} : new int[]{4,63,64}))
                throw new AssertionError(m);
            Signals s = (Signals)a[1];
            if (m.getName().equals("clearNotification")) { cleared++; return null; }
            if (!m.getName().equals("setNotification")) throw new AssertionError(m);
            if (vehicle) feed(s);
            else {
                s.updateBCViewOptions(new BCViewOptions(), 1);
                s.updateBCOilTemperatureValue(new CarBCTemperature(1, 87.5f, 0), 1);
                s.updateBCCoolantTemperature(null, 2);
            }
            return null;
        });
    }

    public static void main(String[] args) throws Exception {
        Path out = Path.of(args[0]);
        Signals burst = new Signals();
        for (int i = 0; i < 260; i++) burst.updateDynamicVehicleInfoHighFrequent(null, 2);
        assert burst.dropped == 4;
        service(DSICarVehicleStates.class, dsi(true));
        service(DSICarKombi.class, dsi(false));
        service(ModelDatapool.class, proxy(ModelDatapool.class, (p,m,a) -> {
            if (m.getName().equals("getBoolean")) return true;
            if (m.getName().equals("getInteger")) return (int)a[0] == 28781 ? -10 : (int)a[0];
            throw new AssertionError(m);
        }));
        ServiceReference other = proxy(ServiceReference.class, (p,m,a) -> 1);
        BundleContext ctx = proxy(BundleContext.class, (p,m,a) -> switch(m.getName()) {
            case "getServiceReferences" -> new ServiceReference[] {other, refs.get(a[0])};
            case "getServiceReference" -> refs.get(a[0]);
            case "getService" -> services.get(a[0]);
            case "ungetService" -> { released++; yield true; }
            default -> throw new AssertionError(m);
        });
        Activator owner = new Activator();
        Thread stop = new Thread(() -> {
            try {
                for (int i=0; i<100 && !Files.exists(out.resolve("model.csv")); i++) Thread.sleep(25);
                Thread.sleep(400);
                Files.createFile(out.resolve("STOP"));
            } catch (Exception e) { throw new AssertionError(e); }
        });
        stop.start();
        owner.record(out.toFile(), ctx);
        stop.join();
        owner.record(out.toFile(), ctx); // duplicate activation cannot truncate
        assert cleared == 2 && released == 3;
        assert Files.exists(out.resolve("DONE"));
        System.out.println(Files.readString(out.resolve("DONE")).trim());

        Path missing = Files.createDirectory(out.resolveSibling("missing"));
        Files.createFile(missing.resolve("ARMED"));
        Activator empty = new Activator();
        BundleContext unavailable = proxy(BundleContext.class, (p,m,a) -> {
            empty.stop(null);
            return null;
        });
        empty.record(missing.toFile(), unavailable);
        assert Files.readString(missing.resolve("DONE")).contains("No valid DSI 14 samples");
        assert Files.readString(missing.resolve("DONE")).contains("No valid DSI 17 samples");
        assert Files.readAllLines(missing.resolve("dynamic.csv")).size() == 1;
        assert Files.readAllLines(missing.resolve("model.csv")).size() == 1;

        Path failed = Files.createDirectory(out.resolveSibling("failed"));
        Files.createFile(failed.resolve("ARMED"));
        Files.createDirectory(failed.resolve("dynamic.csv"));
        new Activator().record(failed.toFile(), ctx);
        assert Files.exists(failed.resolve("FAILED"));
        assert !Files.exists(failed.resolve("DONE"));
    }
}
