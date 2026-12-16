package pq.offroad;

import de.vw.mib.asl.internal.system.DsiCarKombiListenerAdapter;
import org.dsi.ifc.carkombi.BCViewOptions;
import org.dsi.ifc.carvehiclestates.*;
import org.dsi.ifc.global.CarBCTemperature;
import org.dsi.ifc.global.CarViewOption;

/**
 * The P0478T dispatcher deserializes a fresh object per event. Keep the callbacks
 * allocation-free and bounded. Serialization and SD access belong to the worker.
 */
final class Signals extends DsiCarKombiListenerAdapter implements DSICarVehicleStatesListener {
    static final class Event {
        long time;
        int attr, flag;
        Object data;
    }

    private final Event[] queue = new Event[256];
    private int head, count;
    private boolean closed;
    volatile int dropped;

    Signals() {
        for (int i = 0; i < queue.length; i++) queue[i] = new Event();
    }

    private synchronized void put(int attr, Object data, int flag) {
        if (closed) return;
        if (count == queue.length) {
            dropped++;
            return;
        }
        Event e = queue[(head + count++) % queue.length];
        e.time = System.currentTimeMillis();
        e.attr = attr;
        e.data = data;
        e.flag = flag;
    }

    synchronized boolean poll(Event dest) {
        if (count == 0) return false;
        Event e = queue[head];
        dest.time = e.time;
        dest.attr = e.attr;
        dest.flag = e.flag;
        dest.data = e.data;
        e.data = null;
        head = (head + 1) % queue.length;
        count--;
        return true;
    }

    synchronized void closeQueue() { closed = true; }

    public void updateDynamicVehicleInfoHighFrequentViewOptions(DynamicVehicleInfoHighFrequentViewOptions v, int f) { put(12, v, f); }
    public void updateDynamicVehicleInfoHighFrequent(DynamicVehicleInfoHighFrequent v, int f) { put(14, v, f); }
    public void updateSemiStaticVehicleDataViewOptions(SemiStaticDataViewOptions v, int f) { put(16, v, f); }
    public void updateSemiStaticVehicleData(SemiStaticVehicleData v, int f) { put(17, v, f); }
    public void updateBCViewOptions(BCViewOptions v, int f) { put(4, v, f); }
    public void updateBCCoolantTemperature(CarBCTemperature v, int f) { put(63, v, f); }
    public void updateBCOilTemperatureValue(CarBCTemperature v, int f) { put(64, v, f); }
    public void asyncException(int code, String ignored, int request) { put(-1, null, code); }

    // Required by DSICarVehicleStatesListener. None of these are subscribed.
    public void updateOilLevelViewOption(CarViewOption v, int f) {}
    public void updateOilLevelData(OilLevelData v, int f) {}
    public void updateVINViewOption(CarViewOption v, int f) {}
    public void updateVINData(String v, int f) {}
    public void updateKeyViewOption(CarViewOption v, int f) {}
    public void updateKeyData(KeyData v, int f) {}
    public void updateDrvSchoolSystem(boolean v, int f) {}
    public void updateVehicleInfoViewOptions(VehicleInfoViewOptions v, int f) {}
    public void updateDynamicVehicleInfoMidFrequentViewOptions(DynamicVehicleInfoMidFrequentViewOptions v, int f) {}
    public void updateDynamicVehicleInfoMidFrequent(DynamicVehicleInfoMidFrequent v, int f) {}
    public void updateDynamicVehicleInfoSCR(DynamicVehicleInfoSCR v, int f) {}
}
