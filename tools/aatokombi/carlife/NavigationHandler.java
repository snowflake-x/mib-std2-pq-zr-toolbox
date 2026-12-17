package de.vw.mib.asl.internal.carlife.common;

import de.vw.mib.asl.api.navigation.AbstractASLNavigationServicesListener;
import de.vw.mib.asl.internal.carlife.CarlifeHSMTarget;
import de.vw.mib.bap.mqbab2.navsd.functions.CarLifeNav;
import org.dsi.ifc.carlife.DSICarlife;

/** P0478T constructs this listener even when Android Auto has never been started. */
public class NavigationHandler extends AbstractASLNavigationServicesListener {
    private final CarLifeGlobalProperties properties;
    private CarLifeModeHandling mode;

    public NavigationHandler(CarlifeHSMTarget target, CarLifeGlobalProperties properties) {
        this.properties = properties;
        try {
            CarLifeNav.attach(target, properties);
        } catch (Throwable failure) {
            System.out.println("CarLifeNav attach failed: " + failure.getClass().getName());
        }
    }

    public void setModeHandling(CarLifeModeHandling mode) {
        this.mode = mode;
    }

    // This callback reports the built-in navigation, not the phone's guidance.
    // Preserve the factory ownership negotiation independently of the display plugin.
    public void updateGuidanceActive(boolean active) {
        if (mode != null && properties.isConnected()
                && (active || properties.getActiveNavigation() == DSICarlife.APPLICATIONOWNER_MAINUNIT)) {
            mode.getRequiredResourceOwner().setNavigationOwner(active
                    ? DSICarlife.APPLICATIONOWNER_MAINUNIT : DSICarlife.APPLICATIONOWNER_UNKNOWN);
            mode.sendSetMode();
        }
        properties.setHmiRouteGuidanceActive(active);
    }

    public void updateServiceAvailable(boolean available) {}
}
