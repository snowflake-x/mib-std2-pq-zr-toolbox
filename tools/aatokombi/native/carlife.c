/* CN P0478T, ARM EABI. Linked into the offline SAL image by carlife_sal.py.
 * Only the existing command channel owns this callback. No UI calls or locks.
 * The HMI creates a new, fixed-size RAM mailbox for each CarLife connection.
 * Missing reader, short I/O or a stale session must not affect projection. */
typedef unsigned int u32;
typedef unsigned char byte;

struct turn {
    u32 action, kind;
    const char *road;  /* P0478T libstdc++ COW string, UTF-8 */
    u32 segment, remaining, time;
};

struct mailbox {
    u32 magic, session, sequence, start, seconds;
    u32 action, kind, meters, length;
    byte road[192];
    u32 checksum;
};

typedef char check_layout[sizeof(struct mailbox) == 232 && sizeof(struct turn) == 24 ? 1 : -1];

/* Entry points in this exact executable, including its own QNX libc PLT. */
#define method(addr, result, ...) ((result (*)(__VA_ARGS__))(addr))
#define get_errno method(0x14adf0, int *, void)
#define ram_open method(0x14b2d0, int, const char *, int, ...)
#define ram_read method(0x14a778, int, int, void *, u32)
#define ram_write method(0x14a988, int, int, const void *, u32)
#define ram_seek method(0x14a1d8, int, int, int, int)
#define ram_close method(0x14b594, int, int)
#define wall_time method(0x14a9ac, u32, void *)
#define set_status method(0x220c18, void, void *, void *)
#define set_turn method(0x220b98, void, void *, void (*)(const struct turn *))

/* The CLD3 crash record stopped at the Thumb backward branch in this loop.
 * Keep CLN1 byte-for-byte compatible but run the checksum in the same ARM
 * state as the original dispatcher. Both callers use direct BLX. */
static __attribute__((target("arm"), noinline)) u32 digest(const struct mailbox *box) {
    const byte *p = (const byte *)box;
    const byte *end = p + sizeof(*box) - 4;
    u32 value = 2166136261u;
    do {
        value = (value ^ *p++) * 16777619u;
    } while (p != end);
    return value;
}

/* CLD3, little-endian words shared with CarLifeReceiver. The linker reserves
 * zero-filled RAM before stock .data. No pointers or route data in this file. */
struct stats {
    u32 magic, session, video, phase, queries, replies, mask, starts, stops;
    u32 packets, callbacks, writes, failed, stage, error, bytes, sequence;
    u32 ack_size, action, kind;
    u32 status_headers, guide_headers;
};
typedef char check_stats[sizeof(struct stats) == 88 ? 1 : -1];
#define st (*(volatile struct stats *)0x555000)
#define connection method(0x223f94, void *, void)
#define transmit method(0x225f84, int, void *, const void *, u32)
#define stream_init method(0x22ff48, void, void *, const byte *, u32)

enum { IDLE, WAIT_ACK, INVALID, UNSUPPORTED, ACTIVE, QUERY_FAILED, START_FAILED,
       STOP_FAILED, STOPPED, STARTING };
enum { OK, OPEN, READ, HEADER, CHECKSUM, SEEK, WRITE };

/* Separate from CLN1: preserve failure counts even if no mailbox exists.
 * Only the registration path creates the marker. Never append or truncate. */
static void report(int create) {
    int *err = get_errno();
    int saved = *err;
    int fd = ram_open("/dev/shmem/carlife_nav.ready", 1 | create, 0644);
    if (fd >= 0) {
        ram_write(fd, (const void *)&st, sizeof(st));
        ram_close(fd);
    }
    *err = saved;
}

/* Match this SAL's 8-byte CMD header and two transport writes. Use private
 * buffers so a reply cannot clobber the factory parser's current frame. */
static int send_modules(byte command, u32 mask) {
    static const byte lists[3][14] = {
        {8,1, 18,4,8,0,16,1},                 /* ID 0 */
        {8,1, 18,4,8,1,16,1},                 /* ID 1 */
        {8,2, 18,4,8,0,16,1, 18,4,8,1,16,1}   /* both */
    };
    if (!mask || mask > 3) return 0;
    byte header[8];
    u32 n = mask == 3 ? 14 : 8;
    header[0] = header[2] = header[3] = header[4] = 0;
    header[1] = n;
    header[5] = 1;
    header[6] = 0x80;
    header[7] = command;
    void *link = connection();
    return link && transmit(link, header, 8) && transmit(link, lists[mask - 1], n);
}

int version(void *cmd, void *args) {
    st.session++;
    /* Zero all fields following magic and session, including new counters. */
    for (u32 i = 8; i < sizeof(st); ++i) ((volatile byte *)&st)[i] = 0;
    report(0);
    return method(0x22b61c, int, void *, void *)(cmd, args);
}

int video(void *cmd) {
    int result = method(0x22a718, int, void *)(cmd); /* VIDEO_ENCODER_START */
    if (!result) {
        int *err = get_errno();
        int saved = *err;
        st.video++;
        if (st.phase == IDLE || st.phase == STOPPED) {
            st.mask = st.ack_size = 0;
            st.queries++;
            st.phase = WAIT_ACK;
            if (!send_modules(0x43, 3)) st.phase = QUERY_FAILED;
        }
        report(0);
        *err = saved;
    }
    return result;
}

/* P0478T data subscription list. Require a consistent count and an explicit
 * support flag for each ID. Never infer support from a missing field. */
static int supported(const byte *p, u32 n) {
    if (!p || n < 2 || n > 14 || p[0] != 8 || n != 2u + p[1] * 6u) return -1;
    u32 seen = 0, mask = 0;
    for (u32 i = 2; i < n; i += 6) {
        if (p[i] != 18 || p[i+1] != 4 || p[i+2] != 8 || p[i+3] > 1 ||
                p[i+4] != 16 || p[i+5] > 1) return -1;
        u32 bit = 1u << p[i+3];
        if (seen & bit) return -1;
        seen |= bit;
        if (p[i+5]) mask |= bit;
    }
    return mask;
}

void ack(void *stream, const byte *raw, u32 n) {
    int *err = get_errno();
    int saved = *err;
    st.replies++;
    if (st.phase == WAIT_ACK) {
        st.ack_size = n;
        int mask = supported(raw, n);
        if (mask <= 0) st.phase = mask ? INVALID : UNSUPPORTED;
        else {
            st.mask = mask;
            st.starts++;
            st.phase = STARTING;
            st.phase = send_modules(0x45, mask) ? ACTIVE : START_FAILED;
        }
    }
    report(0);
    *err = saved;
    stream_init(stream, raw, n);
}

/* Coalesce legacy CarData requests with the per-session negotiation. The
 * old code queries just ID 0 then starts ID 1 regardless of the response. */
int stock_query(void *cmd) { return st.phase == QUERY_FAILED ? -1 : 0; }
int stock_start(void *cmd) { return st.phase == ACTIVE ? 0 : -1; }
int stop(void *cmd) {
    u32 active = st.phase == ACTIVE ? st.mask : 0;
    st.phase = STOPPED;
    if (active) {
        st.stops++;
        if (!send_modules(0x46, active)) st.phase = STOP_FAILED;
    }
    report(0);
    return st.phase == STOP_FAILED ? -1 : 0;
}

struct cmd_input {
    u32 channel, tx_header, tx_body;
    const byte *header;
    byte *body;
    u32 length, timestamp, type;
};

/* CMD only. The stock header switch omits 0x10030 even though the body
 * decoder handles it. An unrecognised ID otherwise inherits the previous
 * decoder, e.g. module status (0x10026). Clear stale dispatch before parsing.
 * Leave framing, transport size checks, and the OEM callbacks in place. */
void cmd_header(struct cmd_input *cmd) {
    cmd->type = 0;
    method(0x2291fc, void, struct cmd_input *)(cmd);
    if (cmd->channel != 1 || !cmd->length) return;
    const byte *p = cmd->header + 4;
    if (p[0] != 0 || p[1] != 1 || p[2] != 0) return;
    if (p[3] == 0x30) {
        cmd->type = 0x10030;
        st.packets++;
    } else if (p[3] == 0x26) st.status_headers++;
    else if (p[3] == 0x47) st.guide_headers++;
    else return;
    report(0);
}

static int deliver(int fd, const struct turn *t) {
    struct mailbox m;
    if (fd < 0) return OPEN;
    if (ram_read(fd, &m, sizeof(m)) != sizeof(m)) return READ;
    if (m.magic != 0x314e4c43 || !m.session) return HEADER;
    if (m.checksum != digest(&m)) return CHECKSUM;
    if (ram_seek(fd, 0, 0)) return SEEK;
    m.sequence++;
    m.seconds = wall_time((void *)0);
    m.action = t->action;
    if (t->action == 1) m.start = m.sequence;
    else if (t->action != 2) m.start = ~0u;
    m.kind = t->kind;
    m.meters = t->remaining;
    const char *road = t->road;
    u32 n = 0;
    if (road && (t->action == 1 || t->action == 2)) {
        while (n < sizeof(m.road) && road[n]) {
            m.road[n] = (byte)road[n];
            n++;
        }
        if (n == sizeof(m.road)) n = 0;
    }
    m.length = n;
    for (; n < sizeof(m.road); n++) m.road[n] = 0;
    m.checksum = digest(&m);
    int count = ram_write(fd, &m, sizeof(m));
    st.bytes = count;
    if (count != sizeof(m)) return WRITE;
    st.sequence = m.sequence;
    return OK;
}

static void next_turn(const struct turn *t) {
    int *err = get_errno();
    int saved = *err;
    st.callbacks++;
    st.action = t->action;
    st.kind = t->kind;
    st.bytes = 0;
    *err = 0;
    int fd = ram_open("/dev/shmem/carlife_nav", 2);
    int result = deliver(fd, t);
    if (result) {
        st.failed++;
        st.stage = result;
        st.error = *err;
    } else st.writes++;
    if (fd >= 0) ram_close(fd);
    report(0);
    *err = saved;
}

void register_carlife(void *adapter, void *status) {
    set_status(adapter, status);
    set_turn(adapter, next_turn);
    st.magic = 0x33444c43;
    report(000400); /* QNX O_CREAT */
}
