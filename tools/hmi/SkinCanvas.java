package lab;

import de.vw.mib.graphics.image.Image;
import de.vw.mib.widgets.models.*;
import java.awt.*;
import java.awt.image.BufferedImage;
import java.io.*;
import java.nio.*;
import java.nio.file.*;
import java.util.HashMap;
import java.util.Map;
import java.util.zip.InflaterInputStream;


/** Java2D backend for the P0478T skin3 media page. Coordinates are in HMI pixels. */
final class SkinCanvas {
    static final Path SKIN=Path.of("Resources/skin3");
    final BluetoothView view;
    MediaOverlay media=MediaOverlay.EMPTY;
    boolean showLyrics=true;
    final WidgetModel[] w;
    final Rectangle[] boxes;
    final Map<Integer,BufferedImage> textures=new HashMap<>();
    final Map<String,Font> fonts=new HashMap<>();
    final ByteBuffer mcf;
    final Font chinese;
    final int[] keys={186,194,202,210,218,226};

    SkinCanvas(BluetoothView model) throws Exception {
        view=model;
        w=view.widgets;
        mcf=ByteBuffer.wrap(Files.readAllBytes(SKIN.resolve("images.mcf"))).order(ByteOrder.LITTLE_ENDIAN);
        if(mcf.getInt(0)!=0x46434d89) throw new IOException("Invalid skin3 MCF");
        for(File file:SKIN.resolve("Fonts").toFile().listFiles())
            if(file.getName().endsWith(".ttf"))
                fonts.put(file.getName(),Font.createFont(Font.TRUETYPE_FONT,new ByteArrayInputStream(Files.readAllBytes(file.toPath()))));
        chinese=fonts.get("ZYHei_GB18030_c.ttf");
        boxes=new Rectangle[w.length];
        for(int i=0;i<w.length;i++){
            var item=w[i];
            if(item==null) continue;
            Rectangle r=boxes[i]=new Rectangle(item.get_x(),item.get_y(),item.get_width(),item.get_height());
            if(view.parent[i]>=0){
                var parent=boxes[view.parent[i]];
                r.translate(parent.x,parent.y);
            }
        }
        // Dynamic controls have no width until their parent performs layout.
        boxes[33].width=boxes[31].width;
        boxes[63].width=boxes[62].width;
        boxes[157].x=boxes[137].x+(int)BluetoothView.field(view.page,"layoutStatuslineCl51BluetoothIconEuPositionXSkinValue").get(view.page);
        var layout=((ControlBarModel)w[185]).get_layoutAttribsList()[keys.length];
        int x=boxes[185].x+layout.getInsetLeft();
        for(int n=0;n<keys.length;n++){
            int id=keys[n];
            Rectangle r=boxes[id];
            r.x=x;
            r.y=boxes[185].y+layout.getInsetTop();
            r.width=layout.isWidgetSizeRelative(n)?boxes[185].width-x:layout.getWidgetSizeValue(n);
            x+=r.width;
            boxes[id+7].setBounds(r.x,r.y+w[id+7].get_y(),r.width,w[id+7].get_height());
        }
    }

    BufferedImage texture(int id) {
        if(id<=0) return null;
        return textures.computeIfAbsent(id,key->{
            int entry=52+16*(key-1);
            int off=mcf.getInt(entry+8);
            int width=mcf.getShort(off+28),height=mcf.getShort(off+30),format=mcf.getShort(off+32);
            if(mcf.getInt(off+4)!=key || (format!=4356 && format!=4096))
                throw new IllegalArgumentException("Unexpected MCF entry "+key);
            try(var input=new InflaterInputStream(new ByteArrayInputStream(mcf.array(),off+36,mcf.getInt(off+12)))){
                byte[] data=input.readNBytes(width*height*(format==4356?4:1));
                BufferedImage b=new BufferedImage(width,height,BufferedImage.TYPE_INT_ARGB);
                ByteBuffer raw=ByteBuffer.wrap(data);
                for(int y=0;y<height;y++) for(int x=0;x<width;x++)
                    b.setRGB(x,y,format==4356?Integer.rotateRight(raw.getInt(),8):(raw.get()<<24)|0xffffff);
                return b;
            }catch(IOException e){throw new UncheckedIOException(e);}
        });
    }

    void draw(Graphics2D g,Image image,Rectangle r) {
        if(image==null||r.isEmpty()) return;
        var scale=image.getDayImage();
        BufferedImage b=texture(scale.getImageId());
        if (b==null) return;
        var pad=scale.getInsets();
        int width=b.getWidth(),height=b.getHeight();
        if(pad==null || (r.width==width && r.height==height) ||
           pad.left+pad.right>=Math.min(width,r.width) || pad.top+pad.bottom>=Math.min(height,r.height)){
            g.drawImage(b,r.x,r.y,r.width,r.height,null);
            return;
        }
        int[] sx={0,pad.left,width-pad.right,width},sy={0,pad.top,height-pad.bottom,height};
        int[] dx={r.x,r.x+pad.left,r.x+r.width-pad.right,r.x+r.width};
        int[] dy={r.y,r.y+pad.top,r.y+r.height-pad.bottom,r.y+r.height};
        for(int i=0;i<3;i++) for(int j=0;j<3;j++)
            if(sx[i]<sx[i+1] && sy[j]<sy[j+1])
                g.drawImage(b,dx[i],dy[j],dx[i+1],dy[j+1],sx[i],sy[j],sx[i+1],sy[j+1],null);
    }
    void picture(Graphics2D g,int id){
        draw(g,((StaticImageModel)w[id]).get_image(),boxes[id]);
    }
    void text(Graphics2D g,int id,String override,int alignment){
        var item=(TextAreaModel)w[id];
        String title=override==null?item.get_text():override;
        if(title==null||title.isEmpty()) return;
        Rectangle r=boxes[id];
        var attrs=item.get_font();
        Font font=fonts.getOrDefault(attrs.getName(),chinese);
        if(font.canDisplayUpTo(title)>=0) font=chinese;
        g.setFont(font.deriveFont((float)attrs.getSize()));
        var fm=g.getFontMetrics();
        while(title.length()>1 && fm.stringWidth(title)>r.width)
            title=title.substring(0,title.offsetByCodePoints(title.length(),-2))+"…";
        int spare=r.width-fm.stringWidth(title);
        int x=r.x+(alignment==2?spare:alignment==1?spare/2:0);
        g.setColor(Color.WHITE);
        g.drawString(title,x,r.y+(r.height+fm.getAscent()-fm.getDescent())/2);
    }
    static String time(double t){
        int seconds=(int)Math.max(0,t);
        return "%d:%02d".formatted(seconds/60,seconds%60);
    }
    void button(Graphics2D g,int id,boolean down) {
        var item=(ButtonModel)w[id];
        var r=boxes[id];
        var bg=item.get_imagesBackground();
        draw(g,bg[down?1:0],r);
        boolean active=(id==43 && view.repeat!=0)||(id==48 && view.shuffle);
        if(active){
            g.setColor(new Color(52,142,221));
            g.fillRoundRect(r.x+8,r.y+r.height-5,r.width-16,3,3,3);
        }
        var icon=item.get_imagesState()[0];
        var slot=boxes[id<180?id+3:id+5];
        int y=id<180?r.y+(r.height-slot.height)/2:r.y+w[id+4].get_y();
        draw(g,icon,new Rectangle(r.x+(r.width-slot.width)/2,y,slot.width,slot.height));
        if(id>=180) text(g,id+7,null,1);
    }

    void paint(Graphics2D g, double elapsed, String clock, BufferedImage cover, int pressed) {
        g.setRenderingHint(RenderingHints.KEY_INTERPOLATION,RenderingHints.VALUE_INTERPOLATION_BILINEAR);
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING,RenderingHints.VALUE_ANTIALIAS_ON);
        g.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING,RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
        g.setColor(Color.BLACK);
        g.fill(boxes[0]);
        picture(g,1); picture(g,3); picture(g,34);
        picture(g,87); text(g,134,clock,1); picture(g,157);
        if(showLyrics && !media.lines().isEmpty()) media.lyrics(g,chinese,view.song,elapsed);
        else for(int i:new int[]{29,30,33}) text(g,i,null,2);
        var art=(DynamicImageModel)w[37];
        Rectangle r=boxes[37];
        if(art.get_imageResource()!=null && cover!=null){
            draw(g,art.get_borderImage(),r);
            int edge=11, side=Math.min(cover.getWidth(),cover.getHeight());
            int sx=(cover.getWidth()-side)/2,sy=(cover.getHeight()-side)/2;
            g.drawImage(cover,r.x+edge,r.y+edge,r.x+r.width-edge,r.y+r.height-edge,
                    sx,sy,sx+side,sy+side,null);
        }else draw(g,art.get_imageDefault(),r);
        button(g,43,pressed==43); button(g,48,pressed==48);
        double duration=view.song.seconds();
        text(g,61,time(elapsed),2);text(g,63,"−"+time(duration-elapsed),0);
        var slider=(SliderModel)w[56];
        Rectangle line=new Rectangle(boxes[56]);
        draw(g,slider.get_imagesBackground()[0],line);
        line.width=(int)Math.round(line.width*elapsed/duration);
        draw(g,slider.get_imagesProgress()[0],line);
        Rectangle thumb=new Rectangle(boxes[59]);
        thumb.x=line.x+line.width-thumb.width/2;
        draw(g,slider.get_imagesSlider()[0],thumb);
        picture(g,183);picture(g,184);
        for(int id:keys) button(g,id,id==pressed);
    }
    BufferedImage frame(double elapsed,BufferedImage cover){
        var result=new BufferedImage(800,480,BufferedImage.TYPE_INT_RGB);
        var g=result.createGraphics();
        paint(g,elapsed,"20:36",cover,-1);
        g.dispose();
        return result;
    }
    void verify() throws Exception {
        if (!view.page.getName().equals("MEDIA_BT_AUDIO_MAIN") || w.length!=256 ||
                !boxes[37].equals(new Rectangle(504,75,242,242))) throw new AssertionError("Unexpected skin");
        var initial=view.song;
        var dynamic=(DynamicImageModel)w[37];
        var pause=((ButtonModel)w[210]).get_imagesState()[0];
        frame(78,null);
        if(dynamic.get_imageResource()!=null || dynamic.get_imageDefault().getDayImage().getImageId()!=2385)
            throw new AssertionError("Missing factory placeholder");
        view.update(new BluetoothView.Song("测试歌手","测试专辑","封面测试",180,"local:test"),false);
        if(dynamic.get_imageResource()==null || !"local:test".equals(dynamic.get_imageResource().getUrl()) ||
                !"封面测试".equals(((TextAreaModel)w[33]).get_text()) ||
                !"播放".equals(((TextAreaModel)w[217]).get_text()) ||
                pause.equals(((ButtonModel)w[210]).get_imagesState()[0]))
            throw new AssertionError("Playback update failed");
        BufferedImage sample=new BufferedImage(200,200,BufferedImage.TYPE_INT_RGB);
        for(int y=0;y<200;y++) for(int x=0;x<200;x++) sample.setRGB(x,y,0xff4411);
        if((frame(12,sample).getRGB(620,178)&0xffffff)!=0xff4411)
            throw new AssertionError("Cover not drawn");
        view.update(initial,true);
        if(dynamic.get_imageResource()!=null) throw new AssertionError("Stale cover");
        System.out.println("PASS: Mbam init, BT placeholder, alternate cover, play/pause, title, cover reset");
    }
}
