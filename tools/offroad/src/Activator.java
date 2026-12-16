package pq.offroad;

import java.io.File;
import java.io.FileOutputStream;
import org.osgi.framework.BundleActivator;
import org.osgi.framework.BundleContext;

/** One activation per armed HMI start. Never wait on a mount or a service in start(). */
public final class Activator implements BundleActivator, Runnable {
    private BundleContext context;
    volatile boolean stopping;

    public void start(BundleContext c) {
        try {
            context = c;
            Thread thread = new Thread(this, "PQOffroad");
            thread.setDaemon(true);
            thread.setPriority(Thread.MIN_PRIORITY);
            thread.start();
        } catch (Throwable ignored) {
            // Optional instrumentation must not abort bundle startup.
        }
    }

    public void stop(BundleContext c) {
        stopping = true;
    }

    public void run() {
        try {
            String session = System.getProperty("pq.offroad.session");
            if (session == null || session.length() < 1 || session.length() > 24) return;
            for (int i = 0; i < session.length(); i++) {
                char ch = session.charAt(i);
                if (ch < '0' || ch > '9') return;
            }
            for (int n = 0; n < 120 && !stopping; n++) {
                for (int slot = 0; slot < 2; slot++) {
                    File dir = new File(slot == 0 ? "/media/mp000/dump/offroad" :
                                                   "/media/mp001/dump/offroad", session);
                    if (new File(dir, "ARMED").isFile() && !new File(dir, "STOP").exists()) {
                        record(dir, context);
                        return;
                    }
                }
                Thread.sleep(1000);
            }
        } catch (Throwable ignored) {
            // No persistent fallback path on the unit.
        }
    }

    void record(File dir, BundleContext c) throws Exception {
        // Claim a fresh session exclusively. Never truncate a previous drive.
        if (!new File(dir, "RUNNING").createNewFile()) return;
        String outcome = "DONE";
        String message;
        try {
            message = new Recorder().capture(dir, c, this);
        } catch (Throwable failure) {
            outcome = "FAILED";
            message = failure.getClass().getName();
        }
        if (!new File(dir, "ARMED").isFile()) return;
        File tmp = new File(dir, "result.tmp");
        FileOutputStream out = new FileOutputStream(tmp);
        try {
            out.write(message.getBytes("ISO-8859-1"));
            out.write('\n');
        } finally {
            out.close();
        }
        tmp.renameTo(new File(dir, outcome));
    }
}
