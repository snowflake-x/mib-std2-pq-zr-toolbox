package lab;

import java.nio.file.Files;
import generated.de.vw.mib.global.view.internal.script.CommonScript;
import org.dsi.ifc.global.ResourceLocator;
import java.nio.file.Path;

/** Standalone probe, separate from the head unit startup sequence. */
public final class ViewProbe {
    public static void main(String[] args) throws Exception {
        int ok = 0, failed = 0;
        for (String row : Files.readAllLines(Path.of(args[0]))) {
            String entry = row.split("\t")[1];
            if (!entry.startsWith("generated/de/vw/mib/media/view/internal/") || entry.contains("$")) continue;
            try {
                Class<?> type = Class.forName(entry.replace('/', '.').replaceFirst("\\.class$", ""));
                Object view = type.getConstructor().newInstance();
                System.out.println(type.getSimpleName() + " " + type.getMethod("getName").invoke(view));
                ok++;
            } catch (ReflectiveOperationException | LinkageError e) {
                if (failed++ == 0) e.printStackTrace();
            }
        }
        System.out.printf("Media view constructors: %d passed, %d failed%n", ok, failed);
        ResourceLocator sample = new ResourceLocator("MEDIA#F#demo.jpg|test");
        for (boolean available : new boolean[]{true, false}) {
            for (ResourceLocator input : new ResourceLocator[]{null, sample}) {
                CommonScript.runScriptScriptMediaMainScriptCoverImageAvailabilityDeclarationScriptMediaMainScriptCoverImageAvailabilityBehavior(available, input);
                ResourceLocator output = CommonScript.getResourceLocatorToOut(0);
                if (output != (available ? input : null)) throw new AssertionError("Cover reference mismatch");
                System.out.println("Cover test: available=" + available + " input=" + input + " output=" + output);
            }
        }
        System.out.println("Starting original EGL factory");
        Object factory = Class.forName("tsd.opengl.jsr231.EGLFactory").getMethod("getInstance").invoke(null);
        System.out.println("EGL factory: " + factory);
    }
}
