package pq.climate;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.util.zip.CRC32;

/** Computes a compact recovery record on P0478T, where cksum is unavailable. */
public final class BackupCheck {
    /**
     * Prints one CRC per file in argument order, independent of the SD slot.
     * @param paths nonempty files belonging to one installation
     * @throws IOException if a backup cannot be read or is empty
     */
    public static void main(String[] paths) throws IOException {
        byte[] buffer = new byte[32768];
        for (int index = 0; index < paths.length; index++) {
            File file = new File(paths[index]);
            if (file.length() == 0) throw new IOException("Missing or empty recovery file");
            FileInputStream input = new FileInputStream(file);
            CRC32 checksum = new CRC32();
            try {
                int bytesRead;
                while ((bytesRead = input.read(buffer)) != -1) {
                    checksum.update(buffer, 0, bytesRead);
                }
            } finally {
                input.close();
            }
            System.out.println(checksum.getValue());
        }
    }
}
