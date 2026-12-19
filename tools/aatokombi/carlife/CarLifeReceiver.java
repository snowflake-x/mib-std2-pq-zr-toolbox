package de.vw.mib.bap.mqbab2.navsd.functions;

import java.io.DataInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import org.dsi.ifc.carlife.DSICarlife;

/** Read on the HMI timer only. The ARM writer opens this file only for a turn. */
final class CarLifeReceiver {
    private static File path = new File("/dev/shmem/carlife_nav");
    private static File ready = new File("/dev/shmem/carlife_nav.ready");
    private static final String[] PHASE = {"idle", "waitAck", "invalidAck", "unsupported",
            "startSent", "queryFailed", "startFailed", "stopFailed", "stopped", "starting"};
    private static final String[] STAGE = {"none", "open", "read", "header", "checksum", "seek", "write"};
    private static final int MAGIC = 0x314e4c43; // CLN1, see native/carlife.c
    private static final long MAX_AGE = 15000L;
    private final byte[] data = new byte[232];
    private final byte[] diagnostic = new byte[88];
    private final int[] stats = new int[22];
    private boolean unavailable;
    private int session, sequence, generation;
    private long sent, retry, observed;
    private boolean bad, separateClocks, mayHold, holding;
    private CarLifeNav.Turn turn;

    static boolean registered() {
        try { return ready.exists(); } catch (Exception denied) { return false; }
    }

    private static int get(byte[] data, int offset) {
        return (data[offset] & 255) | ((data[offset+1] & 255) << 8)
                | ((data[offset+2] & 255) << 16) | (data[offset+3] << 24);
    }

    private int get(int offset) { return get(data, offset); }

    // Independent of CLN1 and navigation ownership. Keep counters even when
    // several packets arrive within the same 300 ms timer interval.
    void diagnostics(boolean refresh) {
        try {
            DataInputStream in = new DataInputStream(new FileInputStream(ready));
            try { in.readFully(diagnostic); } finally { in.close(); }
            int phase = get(diagnostic, 12), stage = get(diagnostic, 52);
            if (get(diagnostic, 0) != 0x33444c43 || phase < 0 || phase >= PHASE.length
                    || stage < 0 || stage >= STAGE.length) throw new IOException("CLD3");
            boolean all = refresh || unavailable || stats[0] == 0 || stats[1] != get(diagnostic, 4);
            boolean sub = all, callback = all, shm = all;
            for (int i = 0; i < stats.length; i++) {
                int value = get(diagnostic, 4*i);
                if (value != stats[i]) {
                    if (i <= 8 || i == 17) sub = true;
                    else if (i <= 10 || i >= 18) callback = true;
                    else shm = true;
                    stats[i] = value;
                }
            }
            unavailable = false;
            if (sub) CarLifeNav.log("native subscription session=" + stats[1] + " video=" + stats[2]
                    + " phase=" + PHASE[phase] + " query18043=" + stats[4] + " ack10044=" + stats[5]
                    + " ackBytes=" + stats[17] + " mask=" + stats[6] + " start18045=" + stats[7]
                    + " stop18046=" + stats[8]);
            if (callback) CarLifeNav.log("native callback raw10030=" + stats[9] + " calls=" + stats[10]
                    + " action=" + stats[18] + " kind=" + stats[19]
                    + " status10026=" + stats[20] + " guide10047=" + stats[21]);
            if (shm) CarLifeNav.log("native shm ok=" + stats[11] + " failed=" + stats[12]
                    + " lastError=" + STAGE[stage] + " errno=" + stats[14] + " bytes=" + stats[15]
                    + " seq=" + stats[16]);
        } catch (Exception failure) {
            if (!unavailable || refresh) CarLifeNav.log("native CLD3 unavailable " + failure.getClass().getName());
            unavailable = true;
        }
    }

    private void put(int offset, int n) {
        for (int i = 0; i < 4; i++) data[offset+i] = (byte)(n >>> (8*i));
    }

    private int checksum() {
        int hash = 0x811c9dc5;
        for (int i = 0; i < 228; i++) hash = (hash ^ (data[i] & 255)) * 16777619;
        return hash;
    }

    void close() {
        if (session != 0) {
            try { path.delete(); } catch (Exception ignored) {}
        }
        sequence = session = 0;
        bad = separateClocks = mayHold = holding = false;
        observed = 0;
        retry = 0;
        turn = null;
    }

    private void begin(long now) throws IOException {
        // Unlink first. An in-flight old writer can only finish on the old object.
        if (path.exists() && !path.delete()) throw new IOException("old mailbox");
        for (int i = 0; i < data.length; i++) data[i] = 0;
        int token = (int)now + ++generation;
        if (token == 0) token = 1;
        put(0, MAGIC);
        put(4, token);
        put(228, checksum());
        FileOutputStream out = new FileOutputStream(path);
        try { out.write(data); } finally { out.close(); }
        session = token;
        observed = now;
        CarLifeNav.log("native ready CLN1");
    }

    boolean hasInput() { return sequence != 0; }

    CarLifeNav.Turn poll(long now, int owner, boolean stationary) {
        if (now < retry) return null;
        try {
            if (session == 0) begin(now);
            DataInputStream in = new DataInputStream(new FileInputStream(path));
            try { in.readFully(data); } finally { in.close(); }
            if (get(0) != MAGIC || get(4) != session || get(228) != checksum()) {
                // A concurrent write may straddle a read. Retry once before reopening.
                return invalid(now);
            }
            bad = false;
            int seq = get(8);
            if (seq < sequence) return null;
            long previousPoll = observed;
            observed = now;
            if (seq > sequence) {
                sequence = seq;
                int start = get(12), action = get(20), kind = get(24);
                int meters = get(28), length = get(32);
                sent = (get(16) & 0xffffffffL) * 1000L;
                // QNX time() can lead the J9 timer by a fraction of a second.
                // The clocks can also boot in different years. A new sequence
                // was written since the last verified poll, so use that lower
                // bound once, without extending the lifetime on later reads.
                boolean skew = sent > now || (sent != 0 && now - sent >= 86400000L);
                if (skew != separateClocks) {
                    separateClocks = skew;
                    CarLifeNav.log(skew ? "native clock mismatch, using poll interval deltaMs=" + (sent - now)
                            : "native clocks aligned");
                }
                if (skew) sent = previousPoll;
                turn = null;
                mayHold = holding = false;
                CarLifeNav.log("native nextTurn seq=" + seq + " action=" + action
                        + " kind=" + kind + " meters=" + meters + " start=" + start);
                // Keep the start sequence in the native snapshot: a start followed by a
                // progress update can arrive entirely between two polls. Stop latches -1.
                if ((action == 1 || action == 2) && start >= 0 && start <= seq
                        && length >= 0 && length < 192 && meters >= 0 && meters <= 999999) {
                    String road = new String(data, 36, length, "UTF-8");
                    turn = map(kind, CarLifeNav.street(road), meters);
                    if (turn == null) CarLifeNav.log("native unsupported kind=" + kind);
                }
            }
            if (turn != null) {
                boolean stopped = stationary && owner == DSICarlife.APPLICATIONOWNER_DEVICE;
                long age = now - sent;
                // A route may go quiet while the car is stopped. Only retain a
                // previously fresh turn across uninterrupted, verified polls.
                if (age >= 0 && age <= MAX_AGE) {
                    mayHold = stopped;
                } else if (age > MAX_AGE && mayHold && stopped && now >= previousPoll
                        && now - previousPoll <= 2000L) {
                    if (!holding) CarLifeNav.log("native standstill hold seq=" + sequence);
                    holding = true;
                } else {
                    CarLifeNav.log("native stale ageMs=" + age + " seq=" + sequence);
                    turn = null;
                }
            }
            // Some Car+ sessions keep owner UNKNOWN. Require a real route start
            // in this connection, and never change the factory owner's state.
            return owner == DSICarlife.APPLICATIONOWNER_DEVICE || get(12) > 0 ? turn : null;
        } catch (Exception failure) {
            return invalid(now);
        }
    }

    private CarLifeNav.Turn invalid(long now) {
        turn = null;
        if (bad) {
            close();
            retry = now + 3000L;
            CarLifeNav.log("native mailbox unavailable, retry");
        } else {
            bad = true;
        }
        return null;
    }

    // CarLife nextTurn -> AA TurnSide and NextTurnEnum. No guessed exit number.
    static CarLifeNav.Turn map(int kind, String road, int meters) {
        int event;
        int side = 0;
        switch (kind) {
            case 1: event = 14; break; // straight
            case 2: case 8: event = 3; side = kind == 8 ? 1 : 2; break;
            case 3: case 7: event = 4; side = kind == 7 ? 1 : 2; break;
            case 4: case 6: event = 5; side = kind == 6 ? 1 : 2; break;
            case 5: event = 6; side = 1; break; // CN right-hand traffic
            case 9: case 10: event = kind == 9 ? 11 : 12; break;
            case 11: case 12: event = 9; side = kind == 11 ? 1 : 2; break;
            case 23: event = 1; break;
            case 24: event = 17; break;
            default: return null;
        }
        return new CarLifeNav.Turn(road, side, event, meters);
    }
}
