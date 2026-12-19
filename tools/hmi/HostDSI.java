package lab;

import java.io.PrintStream;
import java.lang.reflect.*;
import org.dsi.ifc.startup.*;
import org.dsi.ifc.powermanagement.*;
import org.dsi.ifc.persistence.*;
import org.dsi.ifc.cartimeunitslanguage.*;
import org.dsi.ifc.generalvehiclestates.DSIGeneralVehicleStates;
import java.util.Hashtable;
import org.dsi.ifc.base.ServiceAdmin;
import org.osgi.framework.BundleActivator;
import org.osgi.framework.BundleContext;

/** Simulate startup notifications locally. No connection to vehicle hardware. */
public final class HostDSI implements BundleActivator, ServiceAdmin {
    private final java.util.concurrent.ScheduledExecutorService events =
            java.util.concurrent.Executors.newSingleThreadScheduledExecutor();
    private BundleContext registry;
    private volatile DSIPersistenceListener persistence;
    static final PrintStream log = System.err;
    public void start(BundleContext context) {
        registry = context;
        Hashtable<String,Object> attributes = new Hashtable<>();
        attributes.put("DEVICE_NAME", ServiceAdmin.class.getName());
        attributes.put("DEVICE_INSTANCE", 0);
        context.registerService(ServiceAdmin.class.getName(), this, attributes);
        log.println("[host] registered DSI request recorder");
    }

    public void stop(BundleContext context) { events.shutdownNow(); }

    public boolean startService(String service, int id) {
        log.println("[DSI] requested " + service + " " + id);
        Class<?> api = null;
        for (Class<?> candidate : new Class<?>[]{DSIStartup.class, DSIPowerManagement.class,
                DSICarTimeUnitsLanguage.class, DSIGeneralVehicleStates.class, DSIPersistence.class})
            if (service.equals(candidate.getName())) api = candidate;
        if (api == null) return false;
        Hashtable<String,Object> properties = new Hashtable<>();
        properties.put("DEVICE_NAME", service);
        properties.put("DEVICE_INSTANCE", id);
        Object proxy = Proxy.newProxyInstance(getClass().getClassLoader(),
                new Class<?>[]{api}, this::respond);
        events.schedule(() -> registry.registerService(service, proxy, properties),
                15, java.util.concurrent.TimeUnit.MILLISECONDS);
        return true;
    }

    private Object respond(Object proxy, Method method, Object[] args) throws Exception {
        switch (method.getName()) {
            case "toString": return "HostStartup";
            case "hashCode": return System.identityHashCode(proxy);
            case "equals": return proxy == args[0];
        }
        String name = method.getName();
        log.println("[DSI] " + proxy.getClass().getInterfaces()[0].getSimpleName() + "." + name);
        events.schedule(() -> {
            try { deliver(proxy, name, args); }
            catch (Throwable t) { t.printStackTrace(log); }
        }, 15, java.util.concurrent.TimeUnit.MILLISECONDS);
        return null;
    }

    private Object deliver(Object proxy, String name, Object[] args) throws Exception {
        if (proxy instanceof DSIPersistence && name.startsWith("read")) {
            var listener = persistence;
            if (listener == null) { log.println("[DSI] no persistence listener"); return null; }
            int ns = (int)args[0], missing = DSIPersistence.ERRORCODE_INVALID_KEY;
            long key = (long)args[1];
            log.println("[DSI] empty store " + ns + "/" + key + " -> " + listener.getClass().getName());
            switch (name.replace("Timeout", "")) {
                case "readInt" -> listener.readInt(ns, key, 0, missing);
                case "readString" -> listener.readString(ns, key, "", missing);
                case "readArray" -> listener.readArray(ns, key, new int[0], missing);
                case "readStringArray" -> listener.readStringArray(ns, key, new String[0], missing);
                case "readBuffer" -> listener.readBuffer(ns, key, new byte[0], missing);
            }
        }
        if (name.equals("setNotification")) {
            Object listener = args[args.length-1];
            int[] ids = args[0] instanceof int[] list ? list :
                    args[0] instanceof Integer id ? new int[]{id} :
                    java.util.stream.IntStream.rangeClosed(1, 37).toArray();
            log.println("[DSI] subscriptions " + java.util.Arrays.toString(ids));
            if (proxy instanceof DSIPersistence) persistence = (DSIPersistenceListener) listener;
            if (proxy instanceof DSIPersistence)
                for (int id : ids) if (id == DSIPersistence.ATTR_ACTIVESQLDATABASEMEDIUM)
                    ((DSIPersistenceListener)listener).updateActiveSQLDatabaseMedium(DSIPersistence.MEDIUM_FLASH, 1);
            if (proxy instanceof DSIPowerManagement) {
                var power = (DSIPowerManagementListener) listener;
                for (int id : ids) {
                    if (id == DSIPowerManagement.ATTR_POWERMANAGEMENTSTATE)
                        power.updatePowerManagementState(DSIPowerManagement.POWERSTATE_ON, 0, 1);
                    if (id == DSIPowerManagement.ATTR_CLAMPSIGNAL)
                        power.updateClampSignal(new ClampSignal(true, true, false, false), 1);
                }
            }
            if (proxy instanceof DSICarTimeUnitsLanguage)
                for (int id : ids) if (id == DSICarTimeUnitsLanguage.ATTR_MENULANGUAGE)
                    ((DSICarTimeUnitsLanguageListener)listener).updateMenuLanguage(
                            DSICarTimeUnitsLanguage.MENULANGUAGE_CHINESE_MANDARIN, 1);
            if (!(proxy instanceof DSIStartup)) return null;
            for (Method update : DSIStartupListener.class.getMethods()) {
                if (!update.getName().startsWith("updateDomainStatus")) continue;
                int attr = DSIStartup.class.getField("ATTR_" +
                        update.getName().substring(6).toUpperCase(java.util.Locale.ROOT)).getInt(null);
                for (int id : ids) if (id == attr) {
                    log.println("[DSI] simulated " + update.getName());
                    update.invoke(listener, DSIStartup.DOMAINSTATE_STARTUP_DOMAIN_STATE_FULLY_OPERABLE, 1);
                }
            }
        }
        return null;
    }

    public boolean stopService(String service, int id) {
        log.println("[DSI] stop " + service + " " + id);
        return false;
    }
}
