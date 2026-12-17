package pq.aatokombi;

import java.io.*;
import java.security.MessageDigest;

/** Runs in a separate Foundation VM before the installer remounts the unit. */
public final class Prepare {
    public static void main(String[] args) throws Exception {
        // The J9 class file version predates ldc for class literals.
        DataInputStream patch = new DataInputStream(
            Class.forName("pq.aatokombi.Prepare").getResourceAsStream("/gal.delta"));
        verify(patch, digestFile(args[1]), "AAtoKombi.jar does not match this package");
        verifyHmi(patch, args[0]);
        byte[] image = new byte[patch.readInt()];
        int size = patch.readInt();
        DataInputStream stock = new DataInputStream(new FileInputStream(args[2]));
        stock.readFully(image, 0, size);
        if (stock.read() != -1) throw new IOException("Unexpected GAL size");
        stock.close();
        MessageDigest sha = MessageDigest.getInstance("SHA-1");
        sha.update(image, 0, size);
        verify(patch, sha.digest(), "Original GAL does not match CN PQ P0478T");
        apply(patch, image);
        verify(patch, sha.digest(image), "GAL reconstruction failed");
        patch.close();
        FileOutputStream out = new FileOutputStream(args[3]);
        out.write(image);
        out.close();
        System.out.println("Verified CN PQ P0478T HMI, AAtoKombi and GAL.");
    }

    private static void verifyHmi(DataInputStream patch, String path) throws Exception {
        RandomAccessFile hmi = new RandomAccessFile(path, "r");
        try {
            boolean pq = matchesClasses(patch, hmi);
            boolean zr = matchesClasses(patch, hmi);
            if (!pq && !zr) throw new IOException("HMI does not match supported P0478T plugin classes");
            System.out.println(pq ? "Matched HMI classes: PQ P0478T." : "Matched HMI classes: ZR P0478T on PQ.");
        } finally {
            hmi.close();
        }
    }

    // J9 class positions differ between the two builds. Unrelated HMI changes
    // (including a stale ZIP checksum on rom.classes) do not affect this check.
    private static boolean matchesClasses(DataInputStream patch, RandomAccessFile hmi) throws Exception {
        MessageDigest sha = MessageDigest.getInstance("SHA-1");
        int count = patch.readUnsignedShort();
        for (int i = 0; i < count; i++) {
            hmi.seek(patch.readInt());
            byte[] block = new byte[patch.readInt()];
            hmi.readFully(block);
            sha.update(block);
        }
        byte[] expected = new byte[20];
        patch.readFully(expected);
        return MessageDigest.isEqual(sha.digest(), expected);
    }

    private static byte[] digestFile(String path) throws Exception {
        MessageDigest sha = MessageDigest.getInstance("SHA-1");
        FileInputStream file = new FileInputStream(path);
        byte[] buffer = new byte[32768];
        int n;
        while ((n = file.read(buffer)) != -1) sha.update(buffer, 0, n);
        file.close();
        return sha.digest();
    }

    private static void verify(DataInputStream patch, byte[] actual, String error) throws IOException {
        byte[] expected = new byte[20];
        patch.readFully(expected);
        if (!MessageDigest.isEqual(actual, expected)) throw new IOException(error);
    }

    private static void apply(DataInputStream patch, byte[] image) throws IOException {
        // Reuse the two halves of the original relocation table from the unit.
        for (int i = 0; i < 2; i++)
            System.arraycopy(image, patch.readInt(), image, patch.readInt(), patch.readInt());
        byte[] mask = new byte[32768];
        for (int pos = 0; pos < image.length; pos += mask.length) {
            int n = Math.min(mask.length, image.length - pos);
            patch.readFully(mask, 0, n);
            for (int j = 0; j < n; j++) image[pos + j] ^= mask[j];
        }
    }
}
