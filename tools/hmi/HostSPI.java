package lab;

import java.lang.reflect.*;
import java.util.HashSet;
import java.util.Set;
import org.osgi.framework.BundleActivator;
import org.osgi.framework.BundleContext;

/** Diagnostic adapters only. Never claim an actual display or vehicle service. */
public class HostSPI implements BundleActivator, InvocationHandler {
    private final Set<String> seen = new HashSet<>();
    public void start(BundleContext context) throws Exception {
        // One activator registers the five platform services normally backed by JNI.
        for (String name : new String[]{"debug.spi.DebugSPI", "timer.spi.TimerSPI",
                "graphics.image.spi.ImageSPI", "graphics.font.spi.FontSPI",
                "graphics.display.spi.DisplaySPI"}) {
            Class<?> api = Class.forName("de.vw.mib." + name);
            Object proxy = Proxy.newProxyInstance(api.getClassLoader(), new Class<?>[]{api}, this);
            context.registerService(api.getName(), proxy, null);
            System.out.println("[host] registered " + name);
        }
    }

    public void stop(BundleContext context) {}

    public synchronized Object invoke(Object proxy, Method method, Object[] args) {
        String name = method.getName();
        switch (name) {
            case "toString": return "HostSPI:" + method.getDeclaringClass();
            case "hashCode": return System.identityHashCode(proxy);
            case "equals": return proxy == args[0];
            case "getSystemTime": return System.nanoTime();
            case "getSystemTimeFrequency": return 1000000000L;
            case "getPerformanceIndicatorCount": return 0;
            case "writeTextLogMessages":
                byte[][] messages = (byte[][])args[5];
                for (int i = 0; i < messages.length && i < (int)args[8]; i++)
                    if (messages[i] != null) System.out.println(new String(messages[i]).trim());
                return null;
        }
        if (seen.add(name)) System.out.println("[host] unimplemented " + method);
        Class<?> type = method.getReturnType();
        if (!type.isPrimitive() || type == void.class) return null;
        return Array.get(Array.newInstance(type, 1), 0);
    }
}
