package lab;

import java.awt.*;
import java.awt.image.BufferedImage;
import java.nio.file.*;
import java.io.IOException;
import java.util.*;
import java.util.List;

/** Local artwork and timed text for one simulated Bluetooth track. */
record MediaOverlay(BufferedImage art, List<Line> lines) {
    record Line(long ms,String words) {}
    static final MediaOverlay EMPTY=new MediaOverlay(null,List.of());
    static MediaOverlay load(BufferedImage image,String name) throws IOException {
        if(name.equals("-")) return new MediaOverlay(image,List.of());
        var rows=new ArrayList<Line>();
        for(String row:Files.readAllLines(Path.of(name))){
            int tab=row.indexOf('\t');
            rows.add(new Line(Long.parseLong(row.substring(0,tab)),row.substring(tab+1)));
        }
        return new MediaOverlay(image,List.copyOf(rows));
    }
    int index(long ms){
        int lo=0,hi=lines.size();
        while(lo<hi){
            int mid=(lo+hi)>>>1;
            if(lines.get(mid).ms<=ms) lo=mid+1;
            else hi=mid;
        }
        return lo-1;
    }
    static void centered(Graphics2D g,Font font,String text,int y,Color color){
        int width=438;
        g.setFont(font);
        int length=g.getFontMetrics().stringWidth(text);
        if(length>width){
            g.setFont(font.deriveFont(Math.max(17f,font.getSize2D()*width/length)));
            var fm=g.getFontMetrics();
            if(fm.stringWidth(text)>width){
                int end=0;
                while(end<text.length()){
                    int next=text.offsetByCodePoints(end,1);
                    if(fm.stringWidth(text.substring(0,next)+"…")>width) break;
                    end=next;
                }
                text=text.substring(0,end)+"…";
            }
        }
        g.setColor(color);
        g.drawString(text,255-g.getFontMetrics().stringWidth(text)/2,y);
    }
    void lyrics(Graphics2D graphics,Font font,BluetoothView.Song song,double elapsed){
        var g=(Graphics2D)graphics.create();
        centered(g,font.deriveFont(32f),song.title(),90,Color.WHITE);
        centered(g,font.deriveFont(20f),song.artist()+"  ·  "+song.album(),122,new Color(183,189,196));
        g.setColor(new Color(58,61,65));
        g.drawLine(62,141,448,141);
        g.clipRect(20,146,465,129);
        long ms=Math.round(elapsed*1000);
        int current=index(ms);
        double t=current<0?1:Math.min(1,(ms-lines.get(current).ms)/320.);
        double shift=Math.pow(1-t,3);
        for(int i=Math.max(0,current-2);i<=Math.min(current+1,lines.size()-1);i++){
            double d=i-current+shift;
            float emphasis=(float)Math.max(0,1-Math.abs(d));
            int alpha=(int)(255*Math.min(1,Math.max(0,2-Math.abs(d))));
            Color ink=new Color(146-(int)(65*emphasis),153+(int)(39*emphasis),164+(int)(91*emphasis),alpha);
            centered(g,font.deriveFont(21f+7*emphasis),lines.get(i).words,219+(int)Math.round(42*d),ink);
        }
        g.dispose();
    }

    // Original demo artwork, generated once per track.
    static BufferedImage landscape(Font font,boolean night){
        var b=new BufferedImage(660,660,BufferedImage.TYPE_INT_RGB);
        var g=b.createGraphics();
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING,RenderingHints.VALUE_ANTIALIAS_ON);
        var random=new Random(night?42:123);
        int sky=night?0x09143e:0x164665, horizon=night?0x8cc9ec:0xff9968;
        g.setPaint(new GradientPaint(0,0,new Color(sky),0,384,new Color(horizon),true));
        g.fillRect(0,0,660,660);
        g.setColor(new Color(255,255,255,155));
        for(int i=0;i<(night?350:45);i++) g.fillOval(random.nextInt(660),random.nextInt(285),2,2);
        int sun=night?202:452;
        g.setColor(new Color(night?0xe6ffff:0xffecbb));
        g.fillOval(sun-87,197,174,174);
        for(int layer=0;layer<5;layer++){
            var mountain=new Polygon();
            double noise=0;
            for(int x=0;x<=660;x++){
                noise=noise*.96+random.nextDouble()*4-2;
                double wave=47*Math.sin(.009*x+layer*1.7)+14*Math.cos(.028*x+layer)+noise;
                mountain.addPoint(x,Math.min(391,(int)(282+layer*27+wave)));
            }
            mountain.addPoint(660,392);mountain.addPoint(0,392);
            g.setColor(new Color(12,night?44:32,night?91:58,90+layer*36));
            g.fillPolygon(mountain);
        }
        for(int i=0;i<1900;i++){
            int y=392+random.nextInt(268),x=random.nextInt(660);
            g.setColor(Math.abs(x-sun)<random.nextInt(80)?new Color(255,244,200,150):new Color(3,31,56,95));
            g.fillRect(x,y,random.nextInt(44)+1,random.nextInt(3)+1);
        }
        g.setPaint(new GradientPaint(0,397,new Color(0,15,32,0),0,660,new Color(0,15,32,226)));
        g.fillRect(0,397,660,263);
        g.setColor(Color.WHITE);
        g.setFont(font.deriveFont(56f));
        g.drawString(night?"月 光 航 线":"暮 色 海 岸",47,98);
        g.setFont(new Font(Font.SANS_SERIF,Font.PLAIN,20));
        g.drawString(night?"L U N A R    R O U T E":"D U S K    C O A S T",50,139);
        g.drawString("S T E R E O     /     0"+(night?"2":"1"),47,610);
        g.dispose();
        return b;
    }
}
