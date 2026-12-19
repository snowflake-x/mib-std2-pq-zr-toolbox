package pq.climate;

import java.io.*;
import java.util.zip.CRC32;

/** Join the original 517 frames and the pre-numbered SD frames without decoding pixels. */
public final class Merge {
    /**
     * Writes a combined MCF, preserving the original payload bytes and frame IDs.
     * @param args paths to the original MCF, extra frames and output MCF, in order
     * @throws IOException if a directory is invalid or file access fails
     */
    public static void main(String[] args) throws IOException {
        RandomAccessFile original = new RandomAccessFile(args[0], "r");
        RandomAccessFile extra = new RandomAccessFile(args[1], "r");
        byte[] originalDirectory = directory(original, 517, 1);
        byte[] extraDirectory = directory(extra, 32, 518);
        byte[] merged = new byte[56 + 549 * 16];
        // MCF stores two copies of the table size. Changing either invalidates the
        // header CRC, while the frame count and entries have a separate CRC.
        System.arraycopy(originalDirectory, 0, merged, 0, 52);
        put(merged, 32, 549 * 16);
        put(merged, 36, 549 * 16);
        put(merged, 44, crc(merged, 20, 24));
        put(merged, 48, 549);
        int offset = append(originalDirectory, merged, 0, merged.length);
        append(extraDirectory, merged, 517, offset);
        put(merged, merged.length - 4, crc(merged, 48, merged.length - 52));
        OutputStream out = new BufferedOutputStream(new FileOutputStream(args[2]));
        try {
            out.write(merged);
            copy(original, out);
            copy(extra, out);
        } finally {
            out.close();
            original.close();
            extra.close();
        }
    }

    /**
     * Checks the directory and leaves the file positioned at its first frame.
     * @param file input positioned at the MCF header
     * @param count expected frame count
     * @param firstId first one-based frame ID in this file
     * @return header and directory bytes including the directory checksum
     * @throws IOException if the layout, checksums or frame boundaries are invalid
     */
    private static byte[] directory(RandomAccessFile file, int count, int firstId) throws IOException {
        byte[] data = new byte[56 + 16 * count];
        file.readFully(data);
        if (get(data, 0) != 0x46434d89 || get(data, 48) != count ||
                get(data, 44) != crc(data, 20, 24) ||
                get(data, data.length - 4) != crc(data, 48, data.length - 52))
            throw new IOException("Unexpected MCF directory");
        int offset = data.length;
        for (int i = 0; i < count; i++) {
            int position = 52 + 16 * i;
            if (get(data, position + 4) != i + firstId || get(data, position + 8) != offset)
                throw new IOException("Unexpected frame order");
            offset += get(data, position + 12);
        }
        if (file.length() != offset) throw new IOException("Incomplete MCF");
        return data;
    }

    /**
     * Transfers a validated table into the combined directory.
     * @param source input header and directory
     * @param destination combined header and directory
     * @param start number of frames already in the combined table
     * @param offset byte offset of the next payload in the output file
     * @return byte offset immediately following the appended frames
     */
    private static int append(byte[] source, byte[] destination, int start, int offset) {
        // Entries contain absolute offsets. Enlarging the directory shifts even
        // the original frames, so rebase both sets without changing their IDs.
        for (int position = 52; position < source.length - 4; position += 16) {
            int targetPosition = position + start * 16;
            System.arraycopy(source, position, destination, targetPosition, 16);
            put(destination, targetPosition + 8, offset);
            offset += get(source, position + 12);
        }
        return offset;
    }

    /**
     * Streams the remaining payload within the head unit's limited heap.
     * @param file input positioned past the directory
     * @param out combined MCF stream
     * @throws IOException if a read or write fails
     */
    private static void copy(RandomAccessFile file, OutputStream out) throws IOException {
        byte[] buffer = new byte[32768];
        int bytesRead;
        while ((bytesRead = file.read(buffer)) != -1) out.write(buffer, 0, bytesRead);
    }

    /**
     * Reads a little-endian MCF word.
     * @param data directory bytes
     * @param position byte offset of the word
     * @return raw 32-bit value
     */
    private static int get(byte[] data, int position) {
        return (data[position] & 255) | ((data[position + 1] & 255) << 8)
                | ((data[position + 2] & 255) << 16) | (data[position + 3] << 24);
    }

    /**
     * Writes a little-endian MCF word.
     * @param data directory to update
     * @param position byte offset of the word
     * @param value raw 32-bit value
     */
    private static void put(byte[] data, int position, int value) {
        for (int i = 0; i < 4; i++) data[position + i] = (byte)(value >>> (8 * i));
    }

    /**
     * Computes the checksum for one MCF section.
     * @param data bytes containing the section
     * @param start first byte of the section
     * @param length byte count excluding the stored checksum
     * @return CRC32 bits in the format used by the directory
     */
    private static int crc(byte[] data, int start, int length) {
        CRC32 sum = new CRC32();
        sum.update(data, start, length);
        return (int)sum.getValue();
    }
}
