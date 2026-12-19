package com.microdoc.util;

import java.io.*;
import java.nio.*;
import java.nio.file.Files;
import java.nio.charset.StandardCharsets;

/** Read-only replacement for J9 libswap, limited to observed P0478T types. */
public class ObjectSwapper {
    private static final PrintStream LOG = System.err;
    private ByteBuffer data;
    private boolean config;

    public void open(File source) throws IOException {
        config = source.getName().equals("configurationmanager.res");
        data = ByteBuffer.wrap(Files.readAllBytes(source.toPath())).order(ByteOrder.LITTLE_ENDIAN);
        LOG.println("[res] " + source);
    }

    public void close() { data = null; }

    private int count(int width) {
        int n = data.getInt();
        if (n < 0 || n > data.remaining() / width) throw new IllegalArgumentException("Bad array length " + n);
        return n;
    }

    private String string() {
        int tag = data.getInt();
        int n = count(2);
        if (tag == 9 && n == 0) return null;
        if (tag != 0) throw new IllegalArgumentException("Bad string tag " + tag);
        byte[] bytes = new byte[n*2];
        data.get(bytes);
        return new String(bytes, StandardCharsets.UTF_16LE);
    }

    public Object[] linkAll() {
        Object[] arrays = new Object[count(8)];
        for (int i = 0; i < arrays.length; i++) {
            int type = data.getInt();
            arrays[i] = switch (type) {
                case 1 -> {
                    String[] values = new String[count(8)];
                    for (int j = 0; j < values.length; j++) values[j] = string();
                    yield values;
                }
                case 2 -> { byte[] values = new byte[count(1)]; data.get(values); yield values; }
                case 4 -> {
                    short[] values = new short[count(2)];
                    data.asShortBuffer().get(values);
                    data.position(data.position() + values.length * 2);
                    yield values;
                }
                case 5 -> {
                    int[] values = new int[count(4)];
                    data.asIntBuffer().get(values);
                    data.position(data.position() + values.length * 4);
                    yield values;
                }
                case 6 -> {
                    long[] values = new long[count(8)];
                    data.asLongBuffer().get(values);
                    data.position(data.position() + values.length * 8);
                    yield values;
                }
                case 7 -> {
                    float[] values = new float[count(4)];
                    data.asFloatBuffer().get(values);
                    data.position(data.position() + values.length * 4);
                    yield values;
                }
                default -> throw new IllegalArgumentException("Unsupported type " + type + " at " + data.position());
            };
        }
        if (data.hasRemaining()) throw new IllegalArgumentException("Trailing bytes " + data.remaining());
        // H29.319.93 configuration array 7, flag 66 disables console logging.
        // Change only the diagnostic JVM copy, never the resource on disk.
        if (config && Boolean.getBoolean("lab.console")) {
            ((int[])arrays[7])[2] &= ~(1 << 2);
            LOG.println("[host] keeping diagnostic console enabled");
        }
        return arrays;
    }

    public static void main(String[] files) throws IOException {
        for (String file : files) {
            ObjectSwapper reader = new ObjectSwapper();
            reader.open(new File(file));
            System.out.println(reader.linkAll().length + " arrays");
            reader.close();
        }
    }
}
