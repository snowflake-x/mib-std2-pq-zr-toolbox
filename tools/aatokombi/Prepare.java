package pq.aatokombi;

import java.io.*;
import java.security.MessageDigest;

/** Runs in a separate Foundation VM before the installer remounts the unit. */
public final class Prepare {
    // The released passive and initial subscription receivers. A verified factory backup
    // is still mandatory when upgrading or rolling back a modified live SAL.
    private static final String PRIOR_SAL = "3f922a7cae27e5f735fa11b067e55505c2ba8419";
    private static final String CLD2_SAL = "f2f617a0b396d70e50938141ac2f4e381446a7de";
    private static final String CLD3_SAL = "dcc7499a72ca62f034780660d683da61ee602457";
    public static void main(String[] args) throws Exception {
        // The J9 class file version predates ldc for class literals.
        DataInputStream patch = new DataInputStream(
            Class.forName("pq.aatokombi.Prepare").getResourceAsStream("/gal.delta"));
        boolean restore = args.length == 3 && args[0].equals("--check-sal");
        byte[] plugin = hash(patch);
        if (patch.readInt() != 0x434c4e31) throw new IOException("Missing native CarLife data");
        byte[] original = hash(patch), expected = hash(patch);
        if (restore) {
            checkSal(args[1], args[2], original, expected);
            patch.close();
            return;
        }
        if (!MessageDigest.isEqual(plugin, digestFile(args[1])))
            throw new IOException("AAtoKombi.jar does not match this package");
        prepareGal(patch, args);
        if (args.length == 7) {
            checkSal(args[4], args[5], original, expected);
            int size = patch.readInt(), split = patch.readInt();
            if (size <= 0 || size > 5000000 || split < 0 || split > size)
                throw new IOException("Bad SAL image layout");
            byte[] sal = new byte[size + 4096];
            DataInputStream src = new DataInputStream(new FileInputStream(args[4]));
            src.readFully(sal, 0, split);
            if (split < size) src.readFully(sal, split + 4096, size - split);
            src.close();
            xor(patch, sal);
            if (!MessageDigest.isEqual(expected, MessageDigest.getInstance("SHA-1").digest(sal)))
                throw new IOException("CarLife SAL reconstruction failed");
            FileOutputStream file = new FileOutputStream(args[6]);
            file.write(sal);
            file.close();
            if (!MessageDigest.isEqual(expected, digestFile(args[6])))
                throw new IOException("CarLife SAL staging failed");
            System.out.println("Verified P0478T SAL and CarLife receiver.");
        }
        patch.close();
    }

    private static void checkSal(String stock, String live, byte[] original, byte[] expected) throws Exception {
        if (!MessageDigest.isEqual(original, digestFile(stock)))
            throw new IOException("Original SAL does not match CN PQ P0478T");
        byte[] actual = digestFile(live);
        if (MessageDigest.isEqual(original, actual) || MessageDigest.isEqual(expected, actual)) return;
        if (stock.equals(live) || (!matchesSal(PRIOR_SAL, actual) && !matchesSal(CLD2_SAL, actual)
                && !matchesSal(CLD3_SAL, actual)))
            throw new IOException("Unrecognized live SAL, refusing replacement");
    }

    private static boolean matchesSal(String hex, byte[] actual) {
        byte[] prior = new byte[20];
        for (int i = 0; i < prior.length; i++)
            prior[i] = (byte)Integer.parseInt(hex.substring(2*i, 2*i+2), 16);
        return MessageDigest.isEqual(prior, actual);
    }

    private static void prepareGal(DataInputStream patch, String[] args) throws Exception {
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
        if (!MessageDigest.isEqual(actual, hash(patch))) throw new IOException(error);
    }

    private static byte[] hash(DataInputStream patch) throws IOException {
        byte[] value = new byte[20];
        patch.readFully(value);
        return value;
    }

    private static void apply(DataInputStream patch, byte[] image) throws IOException {
        // Reuse the two halves of the original relocation table from the unit.
        for (int i = 0; i < 2; i++)
            System.arraycopy(image, patch.readInt(), image, patch.readInt(), patch.readInt());
        xor(patch, image);
    }

    private static void xor(DataInputStream patch, byte[] image) throws IOException {
        byte[] mask = new byte[32768];
        for (int pos = 0; pos < image.length; pos += mask.length) {
            int n = Math.min(mask.length, image.length - pos);
            patch.readFully(mask, 0, n);
            for (int j = 0; j < n; j++) image[pos + j] ^= mask[j];
        }
    }
}
