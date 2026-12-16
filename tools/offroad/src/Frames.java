package pq.offroad;

import de.vw.mib.datapool.ModelDatapool;
import generated.de.vw.mib.asl.internal.ListManager;
import generated.de.vw.mib.asl.internal.navigation.map.ss.transformer.NavigationMapSSCompassDataCollector;
import org.dsi.ifc.carkombi.BCViewOptions;
import org.dsi.ifc.carvehiclestates.*;
import org.dsi.ifc.global.CarBCSpeed;
import org.dsi.ifc.global.CarBCTemperature;
import org.dsi.ifc.global.CarViewOption;

/** P0478T field order. Raw DSI numbers and model integers have different scales. */
final class Frames {
    static final String DYNAMIC =
        "time_ms,flag,wheelAngle,vehicleSpeed," +
        "vehicleSpeedState,vehicleSpeedUnit,realVehicleSpeed,realVehicleSpeedState," +
        "realVehicleSpeedUnit,engineSpeed,currentTorque,currentOutputPower," +
        "powermeter,absChargingAirPressure,relChargingAirPressure,longitudinalAcceleration," +
        "lateralAcceleration,yawRate,brakePressure,acceleratorPosition," +
        "systemCycleDistance,torqueDistributionFrontLeft,torqueDistributionFrontRight,torqueDistributionRearLeft," +
        "torqueDistributionRearRight,shiftLight,allWheelDriveTorque,espOversteering," +
        "espUndersteering,espWheelVelocityFrontLeft,espWheelVelocityFrontRight,espWheelVelocityRearLeft," +
        "espWheelVelocityRearRight";
    static final String LIMITS =
        "time_ms,flag,maxOutputPower,maxChargingAirPressure," +
        "maxTorque,engineDisplacement,typeOfInjectionSystem";
    static final String MODEL =
        "time_ms,steeringAngle,altitude,distanceUnit,altimeterDirection,oil," +
        "oilUnit,oilValid,oilExists,coolant,coolantUnit,coolantValid," +
        "coolantExists,velocity,power,powerUnit,powerValid,maxPower," +
        "boost,boostUnit,boostValid,maxBoost,g,gAngle," +
        "gValid,moving,turbo,compassDegree";

    private static void speed(StringBuffer row, CarBCSpeed value) {
        if (value == null) row.append(",,,");
        else row.append(',').append(value.speedValue).append(',').append(value.speedValueState)
                .append(',').append(value.speedUnit);
    }

    static void dynamic(StringBuffer row, DynamicVehicleInfoHighFrequent v) {
        row.append(',').append(v.wheelAngle);
        speed(row, v.vehicleSpeed);
        speed(row, v.realVehicleSpeed);
        row.append(',').append(v.engineSpeed);
        row.append(',').append(v.currentTorque);
        row.append(',').append(v.currentOutputPower);
        row.append(',').append(v.powermeter);
        row.append(',').append(v.absChargingAirPressure);
        row.append(',').append(v.relChargingAirPressure);
        row.append(',').append(v.longitudinalAcceleration);
        row.append(',').append(v.lateralAcceleration);
        row.append(',').append(v.yawRate);
        row.append(',').append(v.brakePressure);
        row.append(',').append(v.acceleratorPosition);
        row.append(',').append(v.systemCycleDistance);
        row.append(',').append(v.torqueDistributionFrontLeft);
        row.append(',').append(v.torqueDistributionFrontRight);
        row.append(',').append(v.torqueDistributionRearLeft);
        row.append(',').append(v.torqueDistributionRearRight);
        row.append(',').append(v.shiftLight);
        row.append(',').append(v.allWheelDriveTorque);
        row.append(',').append(v.espOversteering);
        row.append(',').append(v.espUndersteering);
        row.append(',').append(v.espWheelVelocityFrontLeft);
        row.append(',').append(v.espWheelVelocityFrontRight);
        row.append(',').append(v.espWheelVelocityRearLeft);
        row.append(',').append(v.espWheelVelocityRearRight);
    }

    static void limits(StringBuffer row, SemiStaticVehicleData v) {
        row.append(',').append(v.maxOutputPower);
        row.append(',').append(v.maxChargingAirPressure);
        row.append(',').append(v.maxTorque);
        row.append(',').append(v.engineDisplacement);
        row.append(',').append(v.typeOfInjectionSystem);
    }

    static void temperature(StringBuffer row, int attr, CarBCTemperature v) {
        row.append(attr == 64 ? ",oil," : ",coolant,").append(v.state).append(',')
           .append(v.temperatureValue).append(',').append(v.temperatureUnit);
    }

    private static void option(StringBuffer row, String key, String field, CarViewOption o) {
        row.append(key).append(field).append(',');
        if (o == null) row.append(',');
        else row.append(o.state).append(',').append(o.reason);
        row.append('\n');
    }

    static void options(StringBuffer row, String key, DynamicVehicleInfoHighFrequentViewOptions v) {
        option(row, key, "wheelAngle", v.wheelAngle);
        option(row, key, "vehicleSpeed", v.vehicleSpeed);
        option(row, key, "realVehicleSpeed", v.realVehicleSpeed);
        option(row, key, "engineSpeed", v.engineSpeed);
        option(row, key, "currentTorque", v.currentTorque);
        option(row, key, "currentOutputPower", v.currentOutputPower);
        option(row, key, "powermeter", v.powermeter);
        option(row, key, "absChargingAirPressure", v.absChargingAirPressure);
        option(row, key, "relChargingAirPressure", v.relChargingAirPressure);
        option(row, key, "longitudinalAcceleration", v.longitudinalAcceleration);
        option(row, key, "lateralAcceleration", v.lateralAcceleration);
        option(row, key, "yawRate", v.yawRate);
        option(row, key, "brakePressure", v.brakePressure);
        option(row, key, "acceleratorPosition", v.acceleratorPosition);
        option(row, key, "systemCycleDistance", v.systemCycleDistance);
        option(row, key, "torqueDistributionFrontLeft", v.torqueDistributionFrontLeft);
        option(row, key, "torqueDistributionFrontRight", v.torqueDistributionFrontRight);
        option(row, key, "torqueDistributionRearLeft", v.torqueDistributionRearLeft);
        option(row, key, "torqueDistributionRearRight", v.torqueDistributionRearRight);
        option(row, key, "shiftLight", v.shiftLight);
        option(row, key, "allWheelDriveTorque", v.allWheelDriveTorque);
        option(row, key, "espOversteering", v.espOversteering);
        option(row, key, "espUndersteering", v.espUndersteering);
        option(row, key, "espWheelVelocityFrontLeft", v.espWheelVelocityFrontLeft);
        option(row, key, "espWheelVelocityFrontRight", v.espWheelVelocityFrontRight);
        option(row, key, "espWheelVelocityRearLeft", v.espWheelVelocityRearLeft);
        option(row, key, "espWheelVelocityRearRight", v.espWheelVelocityRearRight);
    }

    static void options(StringBuffer row, String key, SemiStaticDataViewOptions v) {
        option(row, key, "maxOutputPower", v.maxOutputPower);
        option(row, key, "maxChargingAirPressure", v.maxChargingAirPressure);
        option(row, key, "maxTorque", v.maxTorque);
        option(row, key, "engineDisplacement", v.engineDisplacement);
        option(row, key, "typeOfInjectionSystem", v.typeOfInjectionSystem);
    }

    static void options(StringBuffer row, String key, BCViewOptions v) {
        option(row, key, "oilTemperatureValue", v.oilTemperatureValue);
        option(row, key, "coolantTemperature", v.coolantTemperature);
    }

    // modeldatapool.res IDs in MODEL order. Negative means a boolean property.
    private static final int[] IDS = {
        28781, 22564, 13103, -44170, 19643, 51344,
        -50728, -73187, 58482, 32999, -60856, -21590,
        61974, 71670, 23642, -51585, 16054, 18492,
        67506, -32233, 24229, 11578, 38053, -22653,
        -39592, -69404
    };

    static void model(StringBuffer row, ModelDatapool pool) {
        for (int n = 0; n < IDS.length; n++) {
            int id = IDS[n];
            row.append(',');
            if (id < 0) row.append(pool.getBoolean(-id) ? 1 : 0);
            else row.append(pool.getInteger(id));
        }
        row.append(',');
        // Cmop reads item 0 of list 859. Do not fetch missing items or log street names.
        try {
            Object item = ListManager.getASLList(859).getRowItemCacheOnly(0);
            if (item instanceof NavigationMapSSCompassDataCollector) {
                row.append(((NavigationMapSSCompassDataCollector) item).navigation_map_ss_compass_data_degree);
            }
        } catch (Throwable unavailable) {
            // Navigation is optional and may not have started yet.
        }
    }
}
