package lab;

import com.microdoc.util.ObjectSwapper;
import de.vw.mib.app.appadapter.CellValue;
import de.vw.mib.skin.internal.SkinImagePoolImpl;
import de.vw.mib.view.internal.*;
import de.vw.mib.view.internal.treebuilder.WidgetTreeBuilderResDataAccess;
import de.vw.mib.widgets.models.WidgetModel;
import generated.de.vw.mib.global.view.internal.WidgetFactoryImpl;
import generated.de.vw.mib.media.view.internal.Mbam;
import java.io.*;
import java.lang.reflect.*;
import java.util.*;

public final class BluetoothView {
    de.vw.mib.i18n.I18nLanguage language;
    boolean playing=true, shuffle;
    int repeat;
    record Song(String artist,String album,String title,int seconds,String cover) {}
    Song song=new Song("周杰伦","叶惠美","晴天", 269, null);
    CellValue track(CellValue cell,int column) {
        return switch(column) {
            case 0 -> cell.setString(song.album());
            case 1 -> cell.setString(song.artist());
            case 2 -> cell.setObject(song.cover()==null?null:new org.dsi.ifc.global.ResourceLocator(song.cover()));
            case 3 -> cell.setBoolean(song.cover()!=null);
            case 5 -> cell.setString(song.title());
            case 6 -> cell.setInt(song.seconds());
            case 7 -> cell.setInt(1);
            default -> cell;
        };
    }
    void update(Song next, boolean play) throws Exception {
        song=next;
        playing=play;
        for (String name:List.of("ArtistName","AlbumName")) {
            for(Method m:Mbam.class.getDeclaredMethods())
                if(m.getName().startsWith("updateMediaInfo") && m.getName().endsWith(name+"TextOutArray"))
                    call(page,m.getName());
        }
        for(String suffix:List.of("TranslateFilterCriteriaArtistScript","TranslateFilterCriteriaAlbumScript",
            "ScriptTitleNameTextScript","ControlBarButtonPlayPausePlayPauseChoiceScript",
            "CoverContainerScriptCoverImageAvailableScript")) script(suffix);
    }
    final Mbam page = new Mbam();
    final SkinImagePoolImpl skin = new SkinImagePoolImpl();
    final Map<Class<?>,Object> services = new HashMap<>();
    final int[] parent;
    final WidgetModel[] widgets;
    static Object[] data(String path) throws IOException {
        ObjectSwapper reader = new ObjectSwapper();
        reader.open(new File(path));
        return reader.linkAll();
    }
    static Field field(Object o, String name) throws Exception {
        for (Class<?> c=o.getClass(); c!=null; c=c.getSuperclass()) {
            try {
                Field f=c.getDeclaredField(name);
                f.setAccessible(true);
                return f;
            } catch (NoSuchFieldException ignored) {}
        }
        throw new NoSuchFieldException(name);
    }
    static Object call(Object o, String name, Object... arguments) throws Exception {
        for (Class<?> c=o.getClass(); c!=null; c=c.getSuperclass())
            for (Method m:c.getDeclaredMethods())
                if(m.getName().equals(name) && m.getParameterCount()==arguments.length) {
                    m.setAccessible(true);
                    return m.invoke(o,arguments);
                }
        throw new NoSuchMethodException(name);
    }
    Object service(Class<?> type) {
        if (type.isInstance(skin)) return skin;
        if (type==String.class) return "";
        if (type.isPrimitive() && type!=void.class) return Array.get(Array.newInstance(type,1),0);
        if (type.isArray()) return Array.newInstance(type.getComponentType(),0);
        if (!type.isInterface()) return null;
        return services.computeIfAbsent(type,t->Proxy.newProxyInstance(t.getClassLoader(),new Class<?>[]{t},
            (proxy,method,args)-> {
                if (t.getSimpleName().equals("I18nDatapool") && method.getName().equals("getString"))
                    return language.getScalarString((int)args[0]);
                if (method.getName().equals("getInteger")) return switch ((int)args[0]){
                    case 67674 -> 6;  // current source: BT audio
                    case 36147 -> repeat;
                    case 46278 -> playing ? 1 : 2;
                    default -> 0;
                };
                if (method.getName().equals("getCellValue")) return args[1]==song ? track((CellValue)args[0],(int)args[3]) : args[0];
                if (method.getName().equals("getRowItem")) return null;
                return service(method.getReturnType());
            }));
    }
    BluetoothView() throws Exception {
        var logger=Class.forName("de.vw.mib.hmi.internal.ServiceManagerCommon").getField("loggerFactory");
        logger.set(null,service(logger.getType()));
        for(String module:List.of("widgets","animation")) for(Field f:Class.forName("de.vw.mib."+module+".internal.ServiceManager").getFields())
            if (Modifier.isStatic(f.getModifiers()) && !Modifier.isFinal(f.getModifiers()) && f.getType().isInterface()) f.set(null,service(f.getType()));
        language=de.vw.mib.datapool.internal.I18nLanguageBase.createFullLanguage(data("Resources/skin3/i18n/zh_CN.res"));
        Object[] images=data("Resources/skin3/images.res");
        call(skin,"detectFormat",images[2],images[4]);
        call(skin,"setInsetsData",images[1]);
        call(skin,"setScaleImageData",images[2]);
        call(skin,"setImageArrayData",images[3],images[4]);
        int id=(int)call(page,"getInternalViewId");
        var tree=new WidgetTreeBuilderResDataAccess(data("HMI/res/widgetfactory.res"));
        byte[] types=tree.getWidgetTypes(id,-1);
        short[] links=tree.getRelationships(id,-1);
        var clone=new CloneData(types.length,-1);
        widgets=clone.widgets;
        parent=new int[types.length];
        Arrays.fill(parent,-1);
        for(int j=0;j<links.length;) {
            int p=links[j++], count=links[j++];
            for(int i=0;i<count;i++) parent[links[j++]]=p;
        }
        var factory=new WidgetFactoryImpl();
        for(int i=0;i<types.length;i++) if(types[i]!=0) widgets[i]=factory.getWidgetInstance(types[i]);
        field(page,"cd0").set(page,clone);
        field(page,"services").set(page,service(ViewHandlerServices.class));
        field(page,"cellValue").set(page,new CellValue());
        for(Field f:Mbam.class.getDeclaredFields()) if(f.getName().endsWith("ListItemControl")){
            f.setAccessible(true);
            f.set(page, f.getName().equals("avdcAudioCurrentTrackInfoListItemControl") ?
                Proxy.newProxyInstance(f.getType().getClassLoader(),new Class<?>[]{f.getType()},(proxy,m,args)->
                    m.getName().equals("getRowItem") ? song : m.invoke(service(f.getType()),args)) : service(f.getType()));
        }
        call(page,"createSkinValues");
        call(page,"initWidgets");
        script("ImageChoiceCoverImageScript");
        script("ControlBarButtonSourceIconContainerScriptSetIconByIdScript");
        script("ControlBarButtonPlayPausePlayPauseChoiceScript");
        script("ButtonRepeatRepeatIconScript");
        update(song,true);
    }
    void script(String suffix) throws Exception {
        for(Method m:Mbam.class.getDeclaredMethods())
            if(m.getName().startsWith("executeScript_") && m.getName().endsWith(suffix)){
                call(page,m.getName());
                return;
            }
        throw new IllegalArgumentException(suffix);
    }
}
