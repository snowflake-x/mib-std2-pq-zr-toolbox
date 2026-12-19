package pq.climate;

import java.lang.reflect.Method;
import org.osgi.framework.BundleActivator;
import org.osgi.framework.BundleContext;

/** Publishes temporary climate menu visibility during normal PQ HMI startup. */
public final class Menu implements BundleActivator, Runnable {
    private volatile boolean stopped;

    /**
     * Starts a daemon so the OSGi startup thread can continue loading ASL.
     * @param context framework context supplied by the head unit
     */
    public void start(BundleContext context) {
        try {
            Thread worker = new Thread(this, "PQ-Climate");
            worker.setDaemon(true);
            worker.start();
        } catch (Throwable ignored) {
            // Menu visibility must never block HMI startup.
        }
    }

    /**
     * Cancels pending notifications when the worker next wakes.
     * @param context framework context of the stopping bundle
     */
    public void stop(BundleContext context) {
        stopped = true;
    }

    /** Retries visibility updates at roughly 15, 45 and 75 seconds after startup. */
    public void run() {
        // Persistence loads first, then the first row's view options can overwrite it.
        for (int i = 0; i < 3; i++) {
            try {
                Thread.sleep(i == 0 ? 15000 : 30000);
                if (stopped) return;
                publish();
            } catch (Throwable failure) {
                System.err.println("PQ-Climate: menu update failed");
            }
        }
    }

    /**
     * Updates the runtime flag and both ASL menu properties without saving ECU state.
     * @throws Exception if the firmware services cannot be resolved or invoked
     */
    static void publish() throws Exception {
        Class service = Class.forName("de.vw.mib.asl.framework.internal.framework.ServiceManager");
        Object manager = service.getField("aslPropertyManager").get(null);
        // ASLSystemAPIImpl updates the runtime flag before notifying both UI properties.
        // Skip the original setter's separate SystemCommon persistence write.
        Object config = service.getField("configManagerDiag").get(null);
        Method flag = Class.forName("de.vw.mib.configuration.ConfigurationManagerValueSetter")
            .getMethod("setFeatureFlagValue", new Class[] {Class.forName("java.lang.String"), Boolean.TYPE});
        flag.invoke(config, new Object[] {"ASL.Configuration.isSystem_climateMenuIconVisible", Boolean.TRUE});
        Method change = Class.forName("de.vw.mib.asl.ASLPropertyManager").getMethod(
            "valueChangedBoolean", new Class[] {Integer.TYPE, Boolean.TYPE});
        change.invoke(manager, new Object[] {new Integer(1610080), Boolean.TRUE});
        change.invoke(manager, new Object[] {new Integer(2110057), Boolean.TRUE});
        System.out.println("PQ-Climate: menu properties published");
    }
}
