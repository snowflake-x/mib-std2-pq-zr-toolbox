package pq.diff;

import java.io.*;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.*;
import java.util.zip.GZIPInputStream;

/** Standalone J9 Foundation process. Never extract or execute stock package contents. */
public final class FirmwareDiff {
    private static final int BUFFER = 32768;
    private static final String[] ROOTS = {
        "bin", "sbin", "usr/bin", "usr/sbin", "lib", "usr/lib", "tsd/bin",
        "tsd/lib", "tsd/hmi", "j9", "fw", "tsd/dsp"
    };
    private final byte[] buffer = new byte[BUFFER];
    private final TreeMap stock = new TreeMap();
    private final Set aliases = new HashSet();
    private final Set modules = new HashSet();
    private final TreeSet paths = new TreeSet();
    private final File reference, live, out;
    private final String train;
    private String variant;
    private int matched, changed, added, missing, errors;
    private long expanded;
    private BufferedWriter all, changes;

    private FirmwareDiff(String[] args) throws IOException {
        reference = new File(args[0]).getCanonicalFile();
        live = new File(args[1]).getCanonicalFile();
        train = args[2];
        out = new File(args[3]).getCanonicalFile();
    }

    private static void require(boolean ok, String msg) throws IOException {
        if (!ok) throw new IOException(msg);
    }

    private static MessageDigest sha() throws IOException {
        try {
            return MessageDigest.getInstance("SHA-1");
        } catch (NoSuchAlgorithmException ex) {
            throw new IOException("J9 SHA-1 unavailable");
        }
    }

    private static String hex(byte[] bytes) {
        StringBuffer result = new StringBuffer();
        String digits = "0123456789abcdef";
        for (int i = 0; i < bytes.length; ++i) {
            result.append(digits.charAt((bytes[i] & 255) >> 4));
            result.append(digits.charAt(bytes[i] & 15));
        }
        return result.toString();
    }

    private static String clean(String path) throws IOException {
        require(path.length() > 0 && path.length() <= 512 && !path.startsWith("/") &&
                path.indexOf("//") < 0 && path.indexOf('\\') < 0 &&
                "/".concat(path).concat("/").indexOf("/../") < 0 &&
                "/".concat(path).concat("/").indexOf("/./") < 0, "Invalid relative path");
        for (int i = 0; i < path.length(); ++i)
            require(path.charAt(i) >= 32 && path.charAt(i) < 127, "Invalid path character");
        return path;
    }

    private static String installed(String path) {
        // /tsd/bin/system/startup moves these two trees after SWDL.
        if (path.startsWith("tsd/tmp/hmi/")) return "tsd/".concat(path.substring(8));
        if (path.startsWith("tsd/tmp/j9/")) return path.substring(8);
        return path;
    }

    private static String kind(String p) {
        if (p.startsWith("tsd/hmi/ifs/")) return null; // mounted image, compared as a whole
        if (p.endsWith(".jar")) return "JAR";
        if (p.endsWith(".so") || p.indexOf(".so.") >= 0) return "LIB";
        if (p.endsWith(".ifs") || p.endsWith(".jxe") || p.endsWith("/viewhandler.zip") ||
            p.equals("j9/lib/jclFoundation11/classes.zip")) return "IMAGE";
        if (p.equals("tsd/hmi/runHMI.sh") || p.equals("tsd/hmi/HMI/config/bundles.properties"))
            return "HMI";
        if (p.startsWith("bin/") || p.startsWith("sbin/") || p.startsWith("usr/bin/") ||
            p.startsWith("usr/sbin/") || p.startsWith("tsd/bin/") || p.startsWith("fw/") ||
            p.startsWith("tsd/dsp/") || p.equals("j9/bin/j9")) return "BIN";
        return null;
    }

    // Stream compressed bytes through the metainfo2 per-block SHA-1 checks.
    private static final class Checked extends InputStream {
        final InputStream input;
        final MessageDigest hash;
        final Map fields;
        final int block;
        final byte[] single = new byte[1];
        int used, index;
        Checked(File file, Map fields) throws IOException {
            this.fields = fields;
            block = Integer.parseInt(field(fields, "CheckSumSize"));
            require(block > 0 && file.isFile() && file.length() == Long.parseLong(field(fields, "FileSize")),
                    "Missing archive or wrong length");
            hash = sha();
            input = new FileInputStream(file);
        }
        public int read() throws IOException {
            return read(single, 0, 1) == -1 ? -1 : single[0] & 255;
        }
        public int read(byte[] b, int off, int len) throws IOException {
            // J9 Foundation locates the gzip trailer assuming full inflater buffers.
            // A metainfo block may end partway through one, after the gzip header.
            int total = 0;
            while (total < len) {
                int n = input.read(b, off + total, Math.min(len - total, block - used));
                if (n < 0) return total == 0 ? -1 : total;
                hash.update(b, off + total, n);
                total += n;
                used += n;
                if (used == block) verify();
            }
            return total;
        }
        private String key() {
            return index == 0 ? "Checksum" : "Checksum".concat(String.valueOf(index));
        }
        private void verify() throws IOException {
            require(hex(hash.digest()).equalsIgnoreCase(field(fields, key())),
                    "Stock checksum mismatch at ".concat(key()));
            used = 0;
            index++;
        }
        void finish(byte[] buf) throws IOException {
            while (read(buf, 0, buf.length) != -1) { }
            if (used != 0) verify();
            require(index > 0 && !fields.containsKey(key()), "Incomplete stock archive");
        }
        public void close() throws IOException { input.close(); }
    }

    private static String field(Map fields, String name) throws IOException {
        String s = (String)fields.get(name);
        require(s != null && s.length() > 0, "Missing ".concat(name));
        return s;
    }

    private void section(String name, Map fields) throws IOException {
        if ("common".equals(name)) {
            String release = field(fields, "Release");
            require(variant == null && train.startsWith("MST2_") && train.equals(release),
                    "Train mismatch or duplicate release. Package ".concat(release).concat(" / unit ").concat(train));
            variant = field(fields, "Variant");
            System.out.println("Stock and unit ".concat(train));
            return;
        }
        if (!name.startsWith("cpu/") || !name.endsWith("/Application")) return;
        String file = field(fields, "FileName");
        if (!file.endsWith(".tar.gz")) return;
        String dir = name.substring(0, name.lastIndexOf('/'));
        require(variant != null && variant.equals(field(fields, "Variant")) &&
                "/".equals(field(fields, "Destination")) && file.indexOf('/') < 0 &&
                modules.add(dir) && modules.size() <= 256, "Unsupported CPU package layout");
        String rel = clean(dir.concat("/").concat(file));
        File archive = new File(reference, rel);
        require(archive.equals(archive.getCanonicalFile()), "Linked package path");
        if (modules.size() % 8 == 1) System.out.println("Checking ".concat(file));
        try {
            Checked raw = new Checked(archive, fields);
            try {
                GZIPInputStream gzip = new GZIPInputStream(raw, BUFFER);
                try {
                    tar(new DataInputStream(new BufferedInputStream(gzip, BUFFER)));
                    raw.finish(buffer);
                } finally { gzip.close(); }
            } finally { raw.close(); }
        } catch (IOException ex) {
            throw new IOException(file.concat(" - ").concat(ex.toString()));
        }
    }

    private void readPackage() throws IOException {
        File meta = new File(reference, "metainfo2.txt");
        require(meta.isFile() && meta.length() <= 1048576 && meta.equals(meta.getCanonicalFile()),
                "Missing or unsupported stock/metainfo2.txt");
        BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream(meta), "ISO-8859-1"));
        try {
            String name = "", line;
            Map fields = new HashMap();
            while ((line = r.readLine()) != null) {
                line = line.trim();
                if (line.startsWith("[") && line.endsWith("]")) {
                    section(name, fields);
                    fields.clear();
                    name = line.substring(1, line.length()-1).replace('\\', '/');
                } else if ("common".equals(name) || (name.startsWith("cpu/") && name.endsWith("/Application"))) {
                    int eq = line.indexOf('=');
                    if (eq < 1) continue;
                    String value = line.substring(eq + 1).trim();
                    if (value.startsWith("\"") && value.endsWith("\"") && value.length() >= 2)
                        value = value.substring(1, value.length()-1);
                    String key = line.substring(0, eq).trim();
                    require(fields.put(key, value) == null, "Duplicate metadata key ".concat(key));
                }
            }
            section(name, fields);
            // Check that the manifest was not cut off in the middle of its CPU list.
            // Authenticating the vendor signature is outside the scope of this tool.
            require("Signature".equals(name), "Missing final Signature section");
        } finally { r.close(); }
        require(stock.containsKey("tsd/hmi/runHMI.sh") && stock.containsKey("tsd/hmi/HMI/jar/GEM.jar")
                && stock.containsKey("j9/bin/j9") && stock.containsKey("bin/gzip"),
                "Incomplete reference. Need HMI, J9 and CPU base modules");
    }

    private static String text(byte[] h, int at, int len) throws IOException {
        int end = at;
        while (end < at + len && h[end] != 0) ++end;
        return new String(h, at, end - at, "ISO-8859-1");
    }

    private static int octal(byte[] h, int at, int len) throws IOException {
        String s = text(h, at, len).trim();
        for (int i = 0; i < s.length(); i++)
            require(s.charAt(i) >= '0' && s.charAt(i) <= '7', "Invalid tar number");
        return Integer.parseInt(s, 8);
    }

    private void tar(DataInputStream in) throws IOException {
        byte[] h = new byte[512];
        for (;;) {
            in.readFully(h);
            int sum = 0;
            for (int i = 0; i < h.length; ++i) sum += h[i] & 255;
            if (sum == 0) {
                // Require a second end marker and consume padding through the gzip trailer.
                in.readFully(h);
                for (int i = 0; i < h.length; ++i) require(h[i] == 0, "Bad tar end");
                int n;
                while ((n = in.read(buffer)) != -1) {
                    for (int i = 0; i < n; ++i)
                        if (buffer[i] != 0) throw new IOException("Unexpected tar trailer");
                    expanded += n;
                    require(expanded < 2147483648L, "Oversized reference");
                }
                return;
            }
            for (int i = 148; i < 156; ++i) sum += 32 - (h[i] & 255);
            require(sum == octal(h, 148, 8) && "ustar".equals(text(h, 257, 6)), "Bad tar header");
            String path = text(h, 0, 100);
            String prefix = text(h, 345, 155);
            if (prefix.length() > 0) path = prefix.concat("/").concat(path);
            if (path.startsWith("./")) path = path.substring(2);
            int size = octal(h, 124, 12);
            expanded += size + 512L;
            require(expanded < 2147483648L, "Oversized reference");
            if (h[156] == '5' && size == 0) continue;
            path = installed(clean(path));
            if (h[156] == '2' && size == 0) {
                require(!stock.containsKey(path) && aliases.add(path), "Duplicate link");
                continue; // never follow link targets from an update
            }
            require(h[156] == 0 || h[156] == '0', "Unsupported tar member");
            MessageDigest digest = kind(path) == null ? null : sha();
            for (int left = size; left > 0; ) {
                int n = Math.min(left, BUFFER);
                in.readFully(buffer, 0, n);
                if (digest != null) digest.update(buffer, 0, n);
                left -= n;
            }
            in.readFully(buffer, 0, (512 - (size % 512)) % 512);
            if (digest != null) {
                require(!aliases.contains(path) && stock.put(path, hex(digest.digest())) == null,
                        "Duplicate stock file ".concat(path));
                require(stock.size() < 20000, "Too many files");
            }
        }
    }

    private void discover(String name, int depth) throws IOException {
        File dir = new File(live, name);
        if (!dir.exists()) return;
        if (depth > 15 || !dir.equals(dir.getCanonicalFile())) {
            record("UNREADABLE", name, "-", "-");
            return;
        }
        String[] children = dir.list();
        if (children == null) {
            record("UNREADABLE", name, "-", "-");
            return;
        }
        for (int i = 0; i < children.length; ++i) {
            String child = children[i];
            if (child.startsWith("._") || child.equals(".") || child.equals("..")) continue;
            String path = name.concat("/").concat(child);
            if (path.equals("tsd/hmi/ifs") || stock.containsKey(path)) continue;
            File f = new File(live, path);
            if (aliases.contains(path)) {
                // A regular library replacing a stock alias needs review. Never hash through a link.
                if (kind(path) != null && f.equals(f.getCanonicalFile())) record("LINK", path, "-", "-");
                continue;
            }
            if (f.isDirectory()) {
                discover(clean(path), depth + 1);
            } else if (kind(path) != null && f.isFile() && f.equals(f.getCanonicalFile())) {
                paths.add(clean(path));
                require(paths.size() < 25000, "Too many live files");
            }
        }
    }

    private void record(String status, String path, String base, String current) throws IOException {
        String group = kind(path);
        String row = new StringBuffer(status).append('\t').append(group == null ? "DIR" : group)
                .append("\t/").append(path).toString();
        all.write(row);
        all.write('\t');
        all.write(base);
        all.write('\t');
        all.write(current);
        all.write('\n');
        if ("SAME".equals(status)) {
            matched++;
            return;
        }
        if ("MODIFIED".equals(status)) changed++;
        else if ("ADDED".equals(status)) added++;
        else if ("MISSING".equals(status)) missing++;
        else errors++;
        changes.write(row);
        changes.write('\n');
        if (changed + added + missing + errors <= 8) System.out.println(row);
    }

    private void compare(String path) throws IOException {
        String baseline = (String)stock.get(path);
        File f = new File(live, path);
        String status = "UNREADABLE", current = "-";
        try {
            if (!f.equals(f.getCanonicalFile())) {
                status = "LINK";
            } else if (!f.exists()) {
                if (baseline != null) status = "MISSING";
            } else if (f.isFile()) {
                MessageDigest digest = sha();
                long size = f.length(), time = f.lastModified(), count = 0;
                InputStream in = new FileInputStream(f);
                try {
                    int n;
                    while ((n = in.read(buffer)) != -1) {
                        digest.update(buffer, 0, n);
                        count += n;
                    }
                } finally { in.close(); }
                require(count == size && f.length() == size && f.lastModified() == time, "File changed");
                current = hex(digest.digest());
                status = baseline == null ? "ADDED" : baseline.equals(current) ? "SAME" : "MODIFIED";
            }
        } catch (IOException ex) {
            status = "UNREADABLE";
        }
        record(status, path, baseline == null ? "-" : baseline, current);
    }

    private BufferedWriter writer(String name) throws IOException {
        File target = new File(out, name);
        require(target.createNewFile(), "Output file exists");
        return new BufferedWriter(new OutputStreamWriter(new FileOutputStream(target), "UTF-8"));
    }

    private void run() throws IOException {
        readPackage();
        System.out.println("Stock checked. Comparing installed files...");
        paths.addAll(stock.keySet());
        all = writer("files.tsv");
        try {
            changes = writer("changes.txt");
            try {
                all.write("status\tgroup\tpath\tstock_sha1\tunit_sha1\n");
                changes.write(train.concat("\nstatus\tgroup\tpath\n"));
                for (int i = 0; i < ROOTS.length; i++) discover(ROOTS[i], 0);
                Iterator it = paths.iterator();
                while (it.hasNext()) compare((String)it.next());
            } finally { changes.close(); }
        } finally { all.close(); }
        String summary = new StringBuffer(errors == 0 ? "DONE " : "PARTIAL ").append(train)
                .append("  modules=").append(modules.size()).append("\nSame=").append(matched)
                .append("  Modified=").append(changed).append("  Added=").append(added)
                .append("\nMissing=").append(missing).append("  Unverified=").append(errors).toString();
        BufferedWriter marker = writer("summary.tmp");
        try { marker.write(summary.concat("\n")); } finally { marker.close(); }
        require(new File(out, "summary.tmp").renameTo(new File(out, "summary.txt")), "Cannot finish report");
        System.out.println(summary);
    }

    public static void main(String[] args) {
        try {
            if (args.length != 4) throw new IOException("Expected stock, root, train and report directory");
            new FirmwareDiff(args).run();
        } catch (Exception ex) {
            System.err.println("FAILED - ".concat(ex.toString()));
            System.exit(1);
        }
    }
}
