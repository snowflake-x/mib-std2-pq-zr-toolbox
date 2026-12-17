package de.vw.mib.bap.mqbab2.navsd.functions;

import de.vw.mib.bap.mqbab2.common.api.smartphoneintegration.SmartphoneIntegrationService;
import de.vw.mib.bap.mqbpq.audiosd.api.stages.CurrentStationInfoStage;
import de.vw.mib.bap.mqbpq.audiosd.functions.CurrentStationInfo;
import de.vw.mib.bap.mqbpq.common.api.stages.BAPStageContext;
import de.vw.mib.bap.mqbpq.generated.audiosd.serializer.CurrentStationInfo_Status;
import de.vw.mib.bap.mqbpq.generated.navsd.serializer.ManeuverDescriptor_ManeuverDescription;
import de.vw.mib.bap.mqbpq.generated.navsd.serializer.ManeuverDescriptor_StatusArray;
import de.vw.mib.bap.mqbpq.generated.navsd.serializer.TurnToInfo_Status;
import de.vw.mib.bap.mqbpq.navsd.functions.ManeuverDescriptor;
import de.vw.mib.bap.mqbpq.navsd.functions.TurnToInfo;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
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
        CarLifeNav nav = new CarLifeNav(null, null);
        long now = System.currentTimeMillis();
        assert !nav.route(reader, dsi, false, 0, now);
        assert listener[0] == nav;
        listener[0].updateVideoAvailable(true, 1);
        assert nav.route(reader, dsi, true, 2, now);
        assert !NavState.ACTIVE && !AANavReader.carLifeMedia;
        Field pqMedia = CurrentStationInfo.class.getDeclaredField("INSTANCE");
        pqMedia.setAccessible(true);
        pqMedia.set(null, new CurrentStationInfo());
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
        assert trace.contains("videoAvailable=true valid=1");
        assert trace.contains("raw=2,4,270,3 roadChars=4") && !trace.contains("中山南路");
        assert trace.contains("publish pqNav") && trace.contains("publish pqMedia");
        assert trace.contains("publish mqbNav") && trace.contains("publish mqbMedia");
        assert trace.contains("drop stale turn") && trace.contains("unsubscribe");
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
