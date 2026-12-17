"""Minimal compile-time doubles for public CI. No firmware or proprietary code."""
from pathlib import Path
import subprocess


def api(tmp: Path, javac: Path):
    sources = []

    def add(package, name, body="", kind="class", parent=""):
        file = tmp / "stubs" / package.replace(".", "/") / (name + ".java")
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(f"package {package}; public {kind} {name} {parent} {{ {body} }}")
        sources.append(file)

    osgi = "org.osgi.framework"
    base = "org.dsi.ifc.base"
    global_api = "org.dsi.ifc.global"
    vehicle = "org.dsi.ifc.carvehiclestates"
    kombi = "org.dsi.ifc.carkombi"
    add(osgi, "BundleActivator", "void start(BundleContext c); void stop(BundleContext c);", "interface")
    add(osgi, "ServiceReference", "Object getProperty(String key);", "interface")
    add(osgi, "BundleContext", """
        ServiceReference getServiceReference(String name);
        ServiceReference[] getServiceReferences(String name, String filter);
        Object getService(ServiceReference ref);
        boolean ungetService(ServiceReference ref);
    """, "interface")
    add(base, "DSIListener", "void asyncException(int code, String msg, int id);", "interface")
    add(base, "DSIBase", """
        String DEVICE_INSTANCE = "DEVICE_INSTANCE";
        void setNotification(int[] ids, DSIListener listener);
        void clearNotification(int[] ids, DSIListener listener);
    """, "interface")
    for package, name in ((kombi, "DSICarKombi"), (vehicle, "DSICarVehicleStates")):
        add(package, name, kind="interface", parent="extends " + base + ".DSIBase")
        add(package, name + "Listener", kind="interface", parent="extends " + base + ".DSIListener")
    add("de.vw.mib.asl.internal.system", "DsiCarKombiListenerAdapter", """
        public void asyncException(int code, String msg, int id) {}
    """, parent="implements " + kombi + ".DSICarKombiListener")
    add("de.vw.mib.datapool", "ModelDatapool", "int getInteger(int id); boolean getBoolean(int id);", "interface")
    add("de.vw.mib.asl.internal.list", "ASLList", "Object getRowItemCacheOnly(int row);", "interface")
    add("generated.de.vw.mib.asl.internal", "ListManager",
        "public static de.vw.mib.asl.internal.list.ASLList getASLList(int id) {return null;}")
    add("generated.de.vw.mib.asl.internal.navigation.map.ss.transformer", "NavigationMapSSCompassDataCollector",
        "public int navigation_map_ss_compass_data_degree;")
    add(global_api, "CarViewOption", """
        public int state,reason;
        public CarViewOption(int s,int r){state=s;reason=r;}
    """)
    for type_name, value, state, unit in [
        ("CarBCSpeed", "speedValue", "speedValueState", "speedUnit"),
        ("CarBCTemperature", "temperatureValue", "state", "temperatureUnit"),
    ]:
        add(global_api, type_name, f"""
            public int {state},{unit}; public float {value};
            public {type_name}(int s,float v,int u){{{state}=s;{value}=v;{unit}=u;}}
        """)

    def fields(name, options, groups):
        add(vehicle, name, "".join(f"public {t} {names};" for t, names in groups.items()))
        add(vehicle, options, "public org.dsi.ifc.global.CarViewOption " + ",".join(groups.values()) + ";")

    fields("DynamicVehicleInfoHighFrequent", "DynamicVehicleInfoHighFrequentViewOptions", {
        "int": "engineSpeed,powermeter,wheelAngle,currentTorque,systemCycleDistance,torqueDistributionFrontLeft,"
               "torqueDistributionFrontRight,torqueDistributionRearLeft,torqueDistributionRearRight,allWheelDriveTorque",
        "byte": "relChargingAirPressure,acceleratorPosition,shiftLight",
        "float": "longitudinalAcceleration,lateralAcceleration,absChargingAirPressure,currentOutputPower,yawRate,"
                 "brakePressure,espOversteering,espUndersteering,espWheelVelocityFrontLeft,espWheelVelocityFrontRight,"
                 "espWheelVelocityRearLeft,espWheelVelocityRearRight",
        global_api + ".CarBCSpeed": "vehicleSpeed,realVehicleSpeed",
    })
    fields("SemiStaticVehicleData", "SemiStaticDataViewOptions", {
        "int": "maxOutputPower,maxTorque,typeOfInjectionSystem",
        "float": "maxChargingAirPressure,engineDisplacement",
    })
    add(kombi, "BCViewOptions", "public org.dsi.ifc.global.CarViewOption oilTemperatureValue,coolantTemperature;")
    for name in ("OilLevelData", "KeyData", "VehicleInfoViewOptions", "DynamicVehicleInfoMidFrequentViewOptions",
                 "DynamicVehicleInfoMidFrequent", "DynamicVehicleInfoSCR"):
        add(vehicle, name)
    classes = tmp / "test-api"
    subprocess.run([javac, "-Xlint:-options", "--release", "8", "-d", classes, *sources], check=True)
    return str(classes)


def launcher(tmp):
    hmi = tmp / "fixture/tsd/tmp/hmi"
    config = hmi / "HMI/config"
    info = hmi.parents[1] / "etc/swdownload/modules"
    config.mkdir(parents=True)
    info.mkdir(parents=True)
    (info / "hmipq.info").write_text('Version = "4478045"\n')
    (config / "bundles.properties").write_text(
        "Bundle.Startup.Autostart = 1,10,76,19,11,16,18,44,12,13,14,72,17,23,15\n"
        "Bundle.Name.15 = StartupManager\n")
    (hmi / "runHMI.sh").write_text("""#!/bin/sh
VERSION=H29.319.93
# HMI Variant: STD2NavPQ_CHN
VMOPTIONS="$VMOPTIONS -Dbundles.properties=HMI/config/bundles.properties"
VMOPTIONS="$VMOPTIONS  -Dde.vw.mib.asl.framework.internal.lsc.isPQVariant"
BOOTCLASSPATH=original
# BOOTCLASSPATH=other
PARAMETERS="$PARAMETERS -Xbootclasspath:$BOOTCLASSPATH"
""")
    return hmi
