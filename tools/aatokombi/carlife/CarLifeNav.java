package de.vw.mib.bap.mqbab2.navsd.functions;

import de.vw.mib.asl.internal.carlife.CarlifeHSMTarget;
import de.vw.mib.asl.internal.carlife.common.CarLifeGlobalProperties;
import java.io.File;
import java.io.FileOutputStream;
import org.dsi.ifc.carlife.*;
import org.dsi.ifc.global.ResourceLocator;

/** Independent notification listener. Only the shared HMI timer writes cluster state. */
public final class CarLifeNav implements DSICarlifeListener {
    // Video availability is a control signal for checking DSI delivery even if
    // no manoeuvres arrive. No video data is requested.
    private static final int[] ATTRIBUTES = {
        DSICarlife.ATTR_NAVIGATIONNEXTTURNINFO, DSICarlife.ATTR_VIDEOAVAILABLE
    };
    private static volatile CarLifeNav current;
    private static File logFile = new File("/dev/shmem/carlife-nav.log");
    private final CarlifeHSMTarget target;
    private final CarLifeGlobalProperties properties;
    private DSICarlife service;
    private volatile Turn turn;
    private boolean connected;
    private int owner = -1;
    private long reportAt;
    private volatile int callbacks;

    static final class Turn {
        final String road;
        final int side, event;
        final long received = System.currentTimeMillis();

        Turn(String road, int side, int event) {
            this.road = road;
            this.side = side;
            this.event = event;
        }
    }

    CarLifeNav(CarlifeHSMTarget target, CarLifeGlobalProperties properties) {
        this.target = target;
        this.properties = properties;
    }

    public static void attach(CarlifeHSMTarget target, CarLifeGlobalProperties properties) {
        current = new CarLifeNav(target, properties);
        log("attach CN-P0478T CarLife");
        AANavReader.ensureStarted(null);
    }

    static boolean poll(AANavReader reader) {
        CarLifeNav nav = current;
        if (nav == null) return false;
        DSICarlife dsi = nav.properties.isDSIRegistered() ? nav.target.getDSICarLife() : null;
        return nav.route(reader, dsi, nav.properties.isConnected(),
                nav.properties.getActiveNavigation(), System.currentTimeMillis());
    }

    boolean route(AANavReader reader, DSICarlife dsi, boolean online, int navigationOwner, long now) {
        if (service != dsi) subscribe(dsi);
        boolean guiding = online && navigationOwner == DSICarlife.APPLICATIONOWNER_DEVICE;
        if (online != connected || navigationOwner != owner || (online && now >= reportAt)) {
            connected = online;
            owner = navigationOwner;
            log("state connected=" + online + " owner=" + owner + " dsi=" + (dsi != null)
                    + " callbacks=" + callbacks + " turn=" + (turn != null)
                    + " pqNav=" + de.vw.mib.bap.mqbpq.navsd.functions.ManeuverDescriptor.isActive()
                    + " pqMedia=" + de.vw.mib.bap.mqbpq.audiosd.functions.CurrentStationInfo.isActive()
                    + " mqbNav=" + ManeuverDescriptor.isActive()
                    + " mqbMedia=" + de.vw.mib.bap.mqbab2.audiosd.functions.CurrentStationInfo.isActive());
            reportAt = now + 15000L;
        }
        Turn latest = turn;
        if (latest != null && (!guiding || dsi == null || now - latest.received > 90000L)) {
            log(guiding && dsi != null ? "drop stale turn" : "drop inactive turn");
            latest = null;
            turn = null;
        }
        return reader.routeCarLife(online, latest);
    }

    private void subscribe(DSICarlife dsi) {
        DSICarlife previous = service;
        service = dsi;
        turn = null;
        if (previous != null) {
            try {
                previous.clearNotification(ATTRIBUTES, this);
                log("unsubscribe attr=7,9");
            } catch (Throwable failure) {
                log("unsubscribe failed " + failure.getClass().getName());
            }
        }
        if (dsi == null) return;
        try {
            dsi.setNotification(ATTRIBUTES, this);
            log("subscribe requested attr=7,9");
        } catch (Throwable failure) {
            log("subscribe failed " + failure.getClass().getName());
        }
    }

    public void updateNavigationNextTurnInfo(String road, int side, int event, int p3, int p4, int valid) {
        callbacks++;
        int length = road == null ? 0 : road.length();
        log("nextTurn valid=" + valid + " raw=" + side + "," + event + "," + p3 + "," + p4
                + " roadChars=" + length);
        // P0478T has the same signature as the AA event, but no separate distance
        // attribute. Keep the two unconfirmed integers diagnostic-only.
        if (valid != ATTRVALIDFLAG_VALID || !supported(side, event)) {
            turn = null;
            log("ignore invalid or unsupported turn");
            return;
        }
        String street = length == 0 ? "" : road.substring(0, Math.min(length, 48))
                .replace('\n', ' ').replace('\r', ' ').trim();
        int mapped = event == DSICarlife.NAVIGATIONTURNEVENT_DESTINATION ? 17 : event;
        turn = new Turn(street, side, mapped);
    }

    private static boolean supported(int side, int event) {
        if (side < DSICarlife.NAVIGATIONTURNSIDE_UNSPECIFIED || side > DSICarlife.NAVIGATIONTURNSIDE_RIGHT)
            return false;
        if (event == DSICarlife.NAVIGATIONTURNEVENT_DESTINATION) return true;
        if (event < DSICarlife.NAVIGATIONTURNEVENT_DEPART || event > DSICarlife.NAVIGATIONTURNEVENT_STRAIGHT)
            return false;
        // The AA renderer defaults some missing sides to a specific direction.
        return event < DSICarlife.NAVIGATIONTURNEVENT_SLIGHT_TURN
                || event == DSICarlife.NAVIGATIONTURNEVENT_STRAIGHT
                || side != DSICarlife.NAVIGATIONTURNSIDE_UNSPECIFIED;
    }

    public static void bapFailure(String function, Throwable failure) {
        if (current != null && current.connected)
            log("BAP failed " + function + " " + failure.getClass().getName());
    }

    static synchronized void log(String message) {
        try {
            byte[] bytes = (System.currentTimeMillis() + " " + message + "\n").getBytes("UTF-8");
            boolean append = logFile.length() + bytes.length <= 131072L;
            FileOutputStream out = new FileOutputStream(logFile, append);
            try {
                out.write(bytes);
            } finally {
                out.close();
            }
        } catch (Exception ignored) {
            // A read-only or full RAM disk must not stop the HMI timer.
        }
    }

    public void asyncException(int error, String text, int request) {
        log("DSI error=" + error + " request=" + request);
    }

    public void responseSetMode(Resource[] resources, AppState[] states) {}
    public void requestModeChange(Resource[] resources, AppState[] states) {}
    public void updateCallState(CallState call, int valid) {}
    public void updateNowPlayingData(TrackData track, int valid) {}
    public void updatePlaybackState(PlaybackInfo playback, int valid) {}
    public void updatePlaymodeState(PlaymodeInfo mode, int valid) {}
    public void updatePlayposition(int position, int valid) {}
    public void updateCoverArtUrl(ResourceLocator url, int valid) {}
    public void updateDeviceInfo(DeviceInfo device, int valid) {}
    public void updateVideoAvailable(boolean available, int valid) {
        log("videoAvailable=" + available + " valid=" + valid);
    }
}
