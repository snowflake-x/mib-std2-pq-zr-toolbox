package de.vw.mib.bap.mqbab2.navsd.functions;

import de.vw.mib.bap.mqbab2.common.api.smartphoneintegration.SmartphoneIntegrationService;
import de.vw.mib.bap.mqbpq.audiosd.api.stages.CurrentStationInfoStage;
import de.vw.mib.bap.mqbpq.audiosd.functions.CurrentStationInfo;
import de.vw.mib.bap.mqbpq.common.api.stages.BAPStageContext;
import de.vw.mib.bap.mqbpq.generated.audiosd.serializer.CurrentStationInfo_Status;
import de.vw.mib.bap.mqbpq.generated.navsd.serializer.ManeuverDescriptor_ManeuverDescription;
import de.vw.mib.bap.mqbpq.generated.navsd.serializer.ManeuverDescriptor_StatusArray;
import de.vw.mib.bap.mqbpq.generated.navsd.serializer.TurnToInfo_Status;
import de.vw.mib.bap.mqbpq.generated.navsd.serializer.DistanceToNextManeuver_Status;
import de.vw.mib.bap.functions.PropertyListener;
import de.vw.mib.bap.mqbpq.ServiceManager;
import de.vw.mib.format.internal.FixFormatImpl;
import de.vw.mib.bap.mqbpq.navsd.functions.ManeuverDescriptor;
import de.vw.mib.bap.mqbpq.navsd.functions.TurnToInfo;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Path;
import org.dsi.ifc.carlife.DSICarlife;
import org.dsi.ifc.carlife.DSICarlifeListener;

public final class ClusterTest extends TurnToInfo {
    public static void main(String[] args) throws Exception {
        NavState.ACTIVE = true;
        NavState.street = "中山南路";
        TurnToInfo_Status status = new TurnToInfo_Status();
        new ClusterTest().setTurnToInfoStatusData(status);
        assert "中山南路".equals(status.turnToInfo.toString());
        checkTurn(1, 64);
        checkTurn(2, 192);
        System.out.println("PASS  PQ BAP left/right turns and Chinese street name");
        NavState.ACTIVE = false;
        checkCarLife(Path.of(args[0]));
        System.out.println("PASS  CarLife DSI, PQ navigation and media, stop, stale, reconnect and RAM log");
    }

    private static void checkTurn(int side, int expected) throws Exception {
        NavState.direction = AANavReader.mapDirection(4, side, 0);
        NavState.mainElement = AANavReader.mapMainElement(4, side);
        checkDescriptor(expected, 13);
    }

    private static void checkDescriptor(int expected, int element) throws Exception {
        ManeuverDescriptor_StatusArray status = new ManeuverDescriptor_StatusArray();
        Method fill = ManeuverDescriptor.class.getDeclaredMethod(
            "fillManeuverDescriptor", ManeuverDescriptor_StatusArray.class);
        fill.setAccessible(true);
        fill.invoke(new ManeuverDescriptor(), status);
        assert status.getArrayData().size() == 1;
        ManeuverDescriptor_ManeuverDescription turn =
            (ManeuverDescriptor_ManeuverDescription)status.getArrayData().getFirst();
        assert turn.direction == expected && turn.mainElement == element;
    }

    private static void checkCarLife(Path log) throws Exception {
        Field logFile = CarLifeNav.class.getDeclaredField("logFile");
        logFile.setAccessible(true);
        logFile.set(null, log.toFile());
        Path mailbox = log.resolveSibling("carlife_nav");
        Field path = CarLifeReceiver.class.getDeclaredField("path");
        path.setAccessible(true);
        path.set(null, mailbox.toFile());
        Field ready = CarLifeReceiver.class.getDeclaredField("ready");
        ready.setAccessible(true);
        ready.set(null, log.resolveSibling("carlife_nav.ready").toFile());
        DSICarlifeListener[] listener = new DSICarlifeListener[1];
        DSICarlife dsi = (DSICarlife)Proxy.newProxyInstance(ClusterTest.class.getClassLoader(),
                new Class<?>[]{DSICarlife.class}, (proxy, method, args) -> {
                    assert java.util.Arrays.equals((int[])args[0], new int[]{7, 9});
                    if (method.getName().equals("setNotification")) listener[0] = (DSICarlifeListener)args[1];
                    else if (method.getName().equals("clearNotification")) listener[0] = null;
                    else throw new AssertionError(method);
                    return null;
                });
        AANavReader reader = new AANavReader(null);
        Field pqMedia = CurrentStationInfo.class.getDeclaredField("INSTANCE");
        pqMedia.setAccessible(true);
        pqMedia.set(null, new CurrentStationInfo());
        if (Files.exists(log.resolveSibling("arm-0.bin"))) checkNative(reader, dsi, mailbox);
        CarLifeNav nav = new CarLifeNav(null, null);
        long now = System.currentTimeMillis();
        assert !nav.route(reader, dsi, false, 0, now);
        assert listener[0] == nav;
        listener[0].updateVideoAvailable(true, 1);
        assert nav.route(reader, dsi, true, 2, now);
        assert !NavState.ACTIVE && !AANavReader.carLifeMedia;
        listener[0].updateNavigationNextTurnInfo("西湖路", 1, 4, 90, 2, 1);
        nav.route(reader, dsi, true, 2, now);
        checkMedia(4, "◄", "西湖路");
        checkMedia(3, "Android Auto", "");
        nav.route(reader, dsi, true, 0, now);
        checkMedia(4, "Baidu CarLife", "");

        Field instance = ManeuverDescriptor.class.getDeclaredField("INSTANCE");
        instance.setAccessible(true);
        instance.set(null, new ManeuverDescriptor());
        listener[0].updateNavigationNextTurnInfo("中山南路", 2, 4, 270, 3, 1);
        nav.route(reader, dsi, true, 2, now);
        assert NavState.ACTIVE && NavState.distanceMeters == 0;
        checkDescriptor(192, 13);
        TurnToInfo_Status status = new TurnToInfo_Status();
        new ClusterTest().setTurnToInfoStatusData(status);
        assert "中山南路".equals(status.turnToInfo.toString());
        listener[0].updateNavigationNextTurnInfo("左转", 1, 4, 0, 0, 1);
        nav.route(reader, dsi, true, 2, now);
        checkDescriptor(64, 13);
        listener[0].updateNavigationNextTurnInfo("终点", 0, 19, 0, 0, 1);
        nav.route(reader, dsi, true, 2, now);
        checkDescriptor(0, 3);
        listener[0].updateNavigationNextTurnInfo("不应出现", 2, 4, 0, 0, 2);
        nav.route(reader, dsi, true, 2, now);
        assert !NavState.ACTIVE;
        listener[0].updateNavigationNextTurnInfo(null, 0, 4, 0, 0, 1);
        nav.route(reader, dsi, true, 2, now);
        assert !NavState.ACTIVE;
        listener[0].updateNavigationNextTurnInfo(null, 2, 4, 0, 0, 1);
        nav.route(reader, dsi, true, 2, now);
        assert NavState.ACTIVE && NavState.street.isEmpty();
        nav.route(reader, dsi, true, 2, now + 100000);
        assert !NavState.ACTIVE;
        listener[0].updateNavigationNextTurnInfo("中山南路", 1, 4, 0, 0, 1);
        nav.route(reader, dsi, true, 2, now);
        assert NavState.ACTIVE;
        assert !nav.route(reader, null, false, 0, now);
        assert !NavState.ACTIVE && listener[0] == null;
        nav.route(reader, dsi, true, 2, now);
        assert listener[0] == nav && !NavState.ACTIVE;
        instance.set(null, null);
        pqMedia.set(null, null);
        checkMqb(nav, reader, dsi, now);
        String trace = Files.readString(log);
        if (Files.exists(log.resolveSibling("arm-stats.bin"))) {
            assert trace.contains("phase=startSent query18043=1 ack10044=1 ackBytes=14 mask=3 start18045=1");
            assert trace.contains("native callback raw10030=9 calls=9 action=1 kind=99");
            assert trace.contains("native shm ok=0 failed=1 lastError=open errno=2 bytes=0 seq=0");
            assert trace.contains("native shm ok=6 failed=3 lastError=write errno=0 bytes=232 seq=6");
            assert trace.contains("native clock mismatch, using poll interval");
            assert trace.contains("native standstill hold seq=2");
            assert trace.contains("pq distance fid=18 meters=100 value=1000 unit=0 bar=0 accepted=true");
            assert trace.contains("status10026=0 guide10047=0");
        }
        assert trace.contains("videoAvailable=true valid=1");
        assert trace.contains("raw=2,4,270,3 roadChars=4") && !trace.contains("中山南路");
        assert trace.contains("publish pqNav") && trace.contains("publish pqMedia");
        assert trace.contains("publish mqbNav") && trace.contains("publish mqbMedia");
        assert trace.contains("drop stale turn") && trace.contains("unsubscribe");
        assert !trace.contains("示例路") && !trace.contains("西湖路");
    }

    private static void checkNative(AANavReader reader, DSICarlife dsi, Path box) throws Exception {
        long now = 1700000000000L;
        CarLifeNav nativeNav = new CarLifeNav(null, null);
        Path ready = box.resolveSibling("carlife_nav.ready");
        Files.write(ready, Files.readAllBytes(box.resolveSibling("arm-error.bin")));
        nativeNav.route(reader, dsi, true, 0, now);
        Files.write(ready, Files.readAllBytes(box.resolveSibling("arm-stats.bin")));
        assert Files.mismatch(box, box.resolveSibling("arm-0.bin")) == -1;
        byte[] first = Files.readAllBytes(box.resolveSibling("arm-1.bin"));
        Files.write(box, first);
        nativeNav.route(reader, dsi, true, 0, now);
        checkMedia(4, "◄ 90 m", "示例路甲");
        Field stage = ManeuverDescriptor.class.getDeclaredField("INSTANCE");
        stage.setAccessible(true);
        stage.set(null, new ManeuverDescriptor());
        for (int i = 1; i <= 6; i++) {
            Files.write(box, Files.readAllBytes(box.resolveSibling("arm-" + i + ".bin")));
            nativeNav.route(reader, dsi, true, 0, now + i * 500);
            if (i > 3) {
                assert !NavState.ACTIVE;  // stop, late update, unsupported icon
                continue;
            }
            checkDescriptor(i == 3 ? 192 : 64, 13);
            assert NavState.ACTIVE && NavState.distanceMeters == new int[]{0, 90, 23, 33}[i];
            TurnToInfo_Status info = new TurnToInfo_Status();
            new ClusterTest().setTurnToInfoStatusData(info);
            assert (i == 3 ? "示例路乙" : "示例路甲").equals(info.turnToInfo.toString());
        }
        nativeNav.route(reader, dsi, false, 0, now);
        assert !Files.exists(box);
        nativeNav.route(reader, dsi, true, 0, now + 100);
        Files.write(box, first);
        nativeNav.route(reader, dsi, true, 0, now + 200);
        assert !NavState.ACTIVE;
        for (int mode = 0; mode < 5; mode++) {
            CarLifeNav n = new CarLifeNav(null, null);
            n.route(reader, dsi, true, 0, now);
            // Even if two messages arrive within 300 ms, start survives in the update.
            Files.write(box, Files.readAllBytes(box.resolveSibling("arm-2.bin")));
            n.route(reader, dsi, true, 0, now);
            assert NavState.ACTIVE;
            if (mode == 3) {
                byte[] torn = first.clone();
                torn[28] ^= 1;
                Files.write(box, torn);
            }
            if (mode == 4) Files.write(box, new byte[6]);
            n.route(reader, dsi, true, mode == 1 ? 1 : 0, now + (mode == 0 ? 16000 : 500), mode == 2);
            assert !NavState.ACTIVE;
            n.route(reader, null, false, 0, now);
        }
        checkClockDomains(reader, dsi, box, first);
        checkEarlyRead(reader, dsi, box, first);
        checkStoppedTurns(reader, dsi, box, now);
        stage.set(null, null);
        System.out.println("PASS  ARM snapshots to PQ arrows, metres, Chinese street, media, stop, " +
                "built-in priority, timeout, truncated, torn and old-session records");
    }

    private static void checkStoppedTurns(AANavReader reader, DSICarlife dsi, Path box, long now)
            throws Exception {
        // Run the real P0478T formatter and PQ distance stage. Only the service
        // dependencies and final BAP listener are substituted on the desktop.
        Field config = Class.forName("de.vw.mib.format.internal.ServiceManager")
                .getDeclaredField("configurationManager");
        config.setAccessible(true);
        config.set(null, Proxy.newProxyInstance(ClusterTest.class.getClassLoader(),
                new Class<?>[]{config.getType()}, (p, method, args) -> false));
        ServiceManager.createNewInstance();
        ServiceManager.serviceManager.fixFormat = new FixFormatImpl() {
            protected void initServices() {}
        };
        var stage = new de.vw.mib.bap.mqbpq.navsd.functions.DistanceToNextManeuver();
        int[] calls = {0};
        PropertyListener listener = (PropertyListener)Proxy.newProxyInstance(ClusterTest.class.getClassLoader(),
                new Class<?>[]{PropertyListener.class}, (p, method, args) -> {
                    assert method.getName().equals("statusProperty") && stage.getFunctionId() == 18;
                    var status = (DistanceToNextManeuver_Status)args[0];
                    assert status.distanceToNextManeuver.unit == 0 && status.bargraphInfo.bargraphOnOff == 0;
                    assert status.distanceToNextManeuver.distance == (NavState.distanceMeters == 100 ? 1000 : 200);
                    return ++calls[0] > 1; // first delivery not acknowledged
                });
        stage.setDelegate((BAPStageContext)Proxy.newProxyInstance(ClusterTest.class.getClassLoader(),
                new Class<?>[]{BAPStageContext.class}, (p, method, args) -> switch (method.getName()) {
                    case "getPropertyListener" -> listener;
                    case "getInteger" -> 0;
                    case "dequeueBAPEntity" -> new DistanceToNextManeuver_Status();
                    default -> throw new AssertionError(method);
                }));
        Field instance = stage.getClass().getDeclaredField("INSTANCE");
        Field current = CarLifeNav.class.getDeclaredField("current");
        instance.setAccessible(true);
        current.setAccessible(true);
        instance.set(null, stage);
        for (int exit = 0; exit < 6; exit++) {
            CarLifeNav nav = new CarLifeNav(null, null);
            current.set(null, nav);
            nav.route(reader, dsi, true, 2, now, false, 1);
            Files.write(box, Files.readAllBytes(box.resolveSibling("rapid-1.bin")));
            nav.route(reader, dsi, true, 2, now + 300, false, 1);
            checkDescriptor(192, 13);
            assert "示例路乙".equals(NavState.street);
            nav.route(reader, dsi, true, 2, now + 1200, false, 1);
            if (exit == 0) assert calls[0] == 2 : calls[0];
            Files.write(box, Files.readAllBytes(box.resolveSibling("rapid-2.bin")));
            for (int ms = 1500; ms <= 90000; ms += 300) {
                nav.route(reader, dsi, true, 2, now + ms, false, 1);
                assert NavState.ACTIVE && NavState.distanceMeters == 23;
            }
            if (exit == 0) assert calls[0] == 3;
            checkDescriptor(64, 13);
            assert "示例路甲".equals(NavState.street);
            if (exit == 5) Files.write(box, Files.readAllBytes(box.resolveSibling("arm-4.bin")));
            nav.route(reader, dsi, exit != 2, exit == 3 ? 1 : 2, now + 90300, exit == 4,
                    exit == 0 ? 0 : exit == 1 ? -1 : 1);
            assert !NavState.ACTIVE : exit;
            nav.route(reader, null, false, 0, now + 90600);
        }
        instance.set(null, null);
        current.set(null, null);
        System.out.println("PASS  PQ distance, one retry, unmodified street, 90s standstill and six exit paths");
    }

    private static void checkEarlyRead(AANavReader reader, DSICarlife dsi, Path box, byte[] frame)
            throws Exception {
        // On this unit J9 first saw a 100 m turn 260 ms before the QNX second.
        long read = 1797607278740L;
        for (int gap : new int[] {300, 16000}) {
            CarLifeNav nav = new CarLifeNav(null, null);
            nav.route(reader, dsi, true, 0, read - gap);
            byte[] turn = frame.clone();
            System.arraycopy(Files.readAllBytes(box), 4, turn, 4, 4);
            ByteBuffer bytes = ByteBuffer.wrap(turn).order(ByteOrder.LITTLE_ENDIAN);
            bytes.putInt(16, 1797607279).putInt(20, 1).putInt(24, 3).putInt(28, 100);
            writeFrame(box, turn);
            nav.route(reader, dsi, true, 2, read);
            assert NavState.ACTIVE == (gap == 300) : "future timestamp, poll gap " + gap;
            if (gap == 300) {
                checkDescriptor(192, 13);
                assert NavState.distanceMeters == 100;
                nav.route(reader, dsi, true, 2, read + 14000);
                assert NavState.ACTIVE;
                nav.route(reader, dsi, true, 2, read + 15000);
                assert !NavState.ACTIVE;
            }
            nav.route(reader, null, false, 0, read + 16000);
        }
        System.out.println("PASS  Car+ 100 m, QNX 260 ms ahead, long pause and no replay");
    }

    private static void writeFrame(Path box, byte[] turn) throws Exception {
        int hash = 0x811c9dc5;
        for (int i = 0; i < 228; i++) hash = (hash ^ (turn[i] & 255)) * 16777619;
        ByteBuffer.wrap(turn).order(ByteOrder.LITTLE_ENDIAN).putInt(228, hash);
        Files.write(box, turn);
    }

    private static void checkClockDomains(AANavReader reader, DSICarlife dsi, Path box, byte[] frame)
            throws Exception {
        // Same-startup J9 clock and QNX time observed on the PQ/ZR unit.
        long now = 1356999037629L;
        for (int test = 0; test < 5; test++) {
            CarLifeNav nav = new CarLifeNav(null, null);
            nav.route(reader, dsi, true, 0, now);
            byte[] turn = frame.clone();
            System.arraycopy(Files.readAllBytes(box), 4, turn, 4, 4);
            int stamp = test == 2 ? (int)(now / 1000 - 17) : 1797604573;
            ByteBuffer bytes = ByteBuffer.wrap(turn).order(ByteOrder.LITTLE_ENDIAN);
            bytes.putInt(16, stamp);
            writeFrame(box, turn);
            nav.route(reader, dsi, true, 0, now + (test == 1 ? 16000 : 300));
            assert NavState.ACTIVE == (test != 1 && test != 2);
            if (NavState.ACTIVE) {
                checkDescriptor(64, 13);
                assert NavState.distanceMeters == 90;
                nav.route(reader, dsi, true, 0, now + 14000);
                assert NavState.ACTIVE;
                // Re-reading the same sequence must not refresh the timer.
                nav.route(reader, dsi, true, 0, test == 3 ? now - 1 :
                        (test == 4 ? 1797604573000L : now + 16000));
                assert !NavState.ACTIVE;
            }
            nav.route(reader, null, false, 0, now);
        }
        System.out.println("PASS  J9/QNX clock gap, old message, long poll gap, clock change and expiry");
    }

    private static void checkMqb(CarLifeNav nav, AANavReader reader, DSICarlife dsi, long now) throws Exception {
        var media = new de.vw.mib.bap.mqbab2.audiosd.functions.CurrentStationInfo() {
            protected SmartphoneIntegrationService getSmartphoneIntegrationService() {
                return (SmartphoneIntegrationService)Proxy.newProxyInstance(ClusterTest.class.getClassLoader(),
                        new Class<?>[]{SmartphoneIntegrationService.class}, (p, method, args) -> {
                            assert method.getName().equals("getSmarphoneIntegrationActiveConnectionType");
                            return 4;
                        });
            }
        };
        Class<?> stage = media.getClass().getSuperclass();
        Field active = stage.getDeclaredField("INSTANCE");
        active.setAccessible(true);
        active.set(null, media);
        nav.updateNavigationNextTurnInfo("西湖路", 2, 4, 0, 0, 1);
        nav.route(reader, dsi, true, 2, now);
        var status = new de.vw.mib.bap.mqbab2.generated.audiosd.serializer.CurrentStationInfo_Status();
        Method fill = stage.getDeclaredMethod("setStationInfoForMirrorLink", status.getClass());
        fill.setAccessible(true);
        fill.invoke(media, status);
        assert "►".equals(status.primaryInformation.toString());
        assert "西湖路".equals(status.secondaryInformation.toString());

        var descriptor = new de.vw.mib.bap.mqbab2.navsd.functions.ManeuverDescriptor();
        Field navStage = descriptor.getClass().getDeclaredField("INSTANCE");
        navStage.setAccessible(true);
        navStage.set(null, descriptor);
        Field caps = ClusterCaps.class.getDeclaredField("_state");
        caps.setAccessible(true);
        caps.setInt(null, 1);
        nav.route(reader, dsi, true, 2, now);
        assert NavState.ACTIVE && NavState.direction == 192 && !AANavReader.carLifeMedia;
        nav.route(reader, dsi, false, 0, now);
        assert !NavState.ACTIVE;
    }

    private static void checkMedia(int connectionType, String line1, String line2) throws Exception {
        CurrentStationInfo media = new CurrentStationInfo();
        Field context = CurrentStationInfoStage.class.getDeclaredField("context");
        context.setAccessible(true);
        context.set(media, Proxy.newProxyInstance(ClusterTest.class.getClassLoader(),
                new Class<?>[]{BAPStageContext.class}, (proxy, method, args) -> {
                    assert method.getName().equals("getInteger") && args[0].equals(2910018);
                    return connectionType;
                }));
        Method fill = CurrentStationInfo.class.getDeclaredMethod(
                "setBapCurrentStationInfoInfoTextsForMirrorLink", CurrentStationInfo_Status.class);
        fill.setAccessible(true);
        CurrentStationInfo_Status status = new CurrentStationInfo_Status();
        fill.invoke(media, status);
        assert line1.equals(status.infotext_1.toString()) : status.infotext_1;
        assert line2.equals(status.infotext_2.toString()) : status.infotext_2;
    }
}
