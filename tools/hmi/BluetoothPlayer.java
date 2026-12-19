package lab;

import java.awt.*;
import java.awt.event.*;
import java.awt.image.BufferedImage;
import java.io.*;
import java.nio.file.*;
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.util.concurrent.ThreadLocalRandom;
import javax.imageio.ImageIO;
import javax.swing.*;

/** Local demonstration transport. No radio, audio or connection to a vehicle. */
public final class BluetoothPlayer extends JPanel {
    private final SkinCanvas canvas;
    private final BluetoothView model;
    private final BluetoothView.Song[] songs;
    private final MediaOverlay[] media;
    private int current, pressed=-1;
    private double position;
    private long last=System.nanoTime();
    private static final DateTimeFormatter CLOCK=DateTimeFormatter.ofPattern("HH:mm");

    BluetoothPlayer(SkinCanvas canvas,String[] args) throws Exception {
        this.canvas=canvas;
        model=canvas.view;
        boolean demo=args[1].equals("demo");
        BufferedImage first=demo && args[2].equals("-")?MediaOverlay.landscape(canvas.chinese,false):null;
        if(args[2].equals("cover")){
            first=ImageIO.read(new File("input-cover"));
            if(first==null) throw new IOException("Cannot decode cover");
        }
        media=new MediaOverlay[]{
            MediaOverlay.load(first,args[3]),
            MediaOverlay.load(demo?MediaOverlay.landscape(canvas.chinese,true):null,args[4]),
            MediaOverlay.EMPTY
        };
        songs=new BluetoothView.Song[]{
            new BluetoothView.Song(args[5],args[6],args[7],Integer.parseInt(args[8]),first==null?null:"local:first"),
            demo?new BluetoothView.Song("林屿","沿海来信","月光航线",96,"local:second"):
                new BluetoothView.Song("陈奕迅","认了吧","好久不见",250,null),
            new BluetoothView.Song("孙燕姿","The Moment","遇见",215,null)
        };
        select(0);
        position=Double.parseDouble(args[9]);
        setPreferredSize(new Dimension(1000,600));
        setBackground(Color.BLACK);
        var mouse=new MouseAdapter(){
            public void mousePressed(MouseEvent event){
                Point p=logical(event.getPoint());
                pressed=hit(p);
                if(pressed==56) seek(p.x);
                repaint();
            }
            public void mouseDragged(MouseEvent event){
                if(pressed==56) seek(logical(event.getPoint()).x);
            }
            public void mouseReleased(MouseEvent event){
                int key=pressed;
                pressed=-1;
                if(key==56) last=System.nanoTime();
                if(key>0 && key==hit(logical(event.getPoint()))) dispatch(key);
                repaint();
            }
        };
        addMouseListener(mouse);
        addMouseMotionListener(mouse);
        bind("SPACE",210);bind("LEFT",202);bind("RIGHT",218);
        bind("L",37);bind("R",43);bind("S",48);
    }
    void bind(String key,int code){
        getInputMap(WHEN_IN_FOCUSED_WINDOW).put(KeyStroke.getKeyStroke(key),key);
        getActionMap().put(key,new AbstractAction(){
            public void actionPerformed(ActionEvent e){dispatch(code);}
        });
    }
    double scale(){return Math.min(getWidth()/800.,getHeight()/480.);}
    Point logical(Point p){
        double s=scale();
        return new Point((int)((p.x-getWidth()/2.)/s+400),(int)((p.y-getHeight()/2.)/s+240));
    }
    int hit(Point p){
        if(canvas.boxes[37].contains(p)) return 37;
        for(int i:canvas.keys) if(canvas.boxes[i].contains(p)) return i;
        for(int i:new int[]{43,48}) if(canvas.boxes[i].contains(p)) return i;
        var slider=new Rectangle(canvas.boxes[56]);
        slider.grow(0,16);
        return slider.contains(p)?56:-1;
    }
    void seek(int x){
        var r=canvas.boxes[56];
        position=Math.max(0,Math.min(1,(x-r.x)/(double)r.width))*model.song.seconds();
        repaint();
    }
    void dispatch(int key){
        try {
            switch(key){
                case 37 -> canvas.showLyrics=!canvas.showLyrics;
                case 210 -> model.update(model.song,!model.playing);
                case 202,218 -> select(current+(key==202?-1:1));
                case 43 -> {model.repeat=(model.repeat+1)%3;model.script("ButtonRepeatRepeatIconScript");}
                case 48 -> model.shuffle=!model.shuffle;
                case 194,186,226 -> menu(key);
            }
            last=System.nanoTime();
            repaint();
        }catch(Exception e){throw new IllegalStateException(e);}
    }
    void select(int index) throws Exception {
        current=Math.floorMod(index,songs.length);
        position=0;
        canvas.media=media[current];
        model.update(songs[current],true);
        last=System.nanoTime();
        repaint();
    }
    void menu(int key){
        JPopupMenu pop=new JPopupMenu();
        if(key==194){
            for(int i=0;i<songs.length;i++){
                int id=i;
                var item=pop.add(songs[i].title()+" · "+songs[i].artist());
                item.addActionListener(e->{try{select(id);}catch(Exception ex){throw new IllegalStateException(ex);}});
            }
        } else if(key==186) pop.add("✓ 蓝牙音频 · 本地模拟").setEnabled(false);
        else{
            pop.add("Mac 模拟选项").setEnabled(false);
            pop.add("切换歌词 · L").addActionListener(e->dispatch(37));
            pop.add("循环模式 · R").addActionListener(e->dispatch(43));
            pop.add("随机播放 · S").addActionListener(e->dispatch(48));
            pop.add("重置进度").addActionListener(e->seek(0));
        }
        var r=canvas.boxes[key];
        int x=(int)(getWidth()/2.+(r.x-400)*scale());
        int y=(int)(getHeight()/2.+(r.y-240)*scale());
        pop.show(this,Math.min(x,getWidth()-pop.getPreferredSize().width),y-pop.getPreferredSize().height);
    }
    void tick(){
        if(!model.playing || pressed==56) return;
        long now=System.nanoTime();
        position+=(now-last)/1e9;
        last=now;
        if(position>=model.song.seconds()){
            if(model.repeat==2) position=0;
            else if(current==songs.length-1 && model.repeat==0 && !model.shuffle) {
                position=model.song.seconds();
                dispatch(210);
            } else {
                try { select(current+(model.shuffle?ThreadLocalRandom.current().nextInt(1,songs.length):1)); }
                catch(Exception e){throw new IllegalStateException(e);}
            }
        }
        repaint();
    }
    @Override protected void paintComponent(Graphics graphics){
        super.paintComponent(graphics);
        Graphics2D g=(Graphics2D)graphics.create();
        double s=scale();
        g.translate((getWidth()-800*s)/2,(getHeight()-480*s)/2);
        g.scale(s,s);
        g.clipRect(0,0,800,480);
        canvas.paint(g,position,LocalTime.now().format(CLOCK),canvas.media.art(),pressed);
        g.dispose();
    }
    private void testMouse(int event,int id,double fraction){
        Rectangle r=canvas.boxes[id];
        int x=(int)Math.round(getWidth()/2.+(r.x+fraction*r.width-400)*scale());
        int y=(int)Math.round(getHeight()/2.+(r.getCenterY()-240)*scale());
        dispatchEvent(new MouseEvent(this,event,System.currentTimeMillis(),0,x,y,1,false));
    }
    private void verifyInput(){
        setSize(1000,700); // Include letterboxing in the coordinate test.
        testMouse(MouseEvent.MOUSE_PRESSED,210,.5);
        testMouse(MouseEvent.MOUSE_RELEASED,210,.5);
        double frozen=position;
        tick();
        if(model.playing || position!=frozen) throw new AssertionError("Pause click");
        getActionMap().get("RIGHT").actionPerformed(null);
        if(canvas.media!=media[1] || model.song!=songs[1] || !model.playing) throw new AssertionError("Next track");
        testMouse(MouseEvent.MOUSE_PRESSED,56,.2);
        testMouse(MouseEvent.MOUSE_DRAGGED,56,.5);
        testMouse(MouseEvent.MOUSE_RELEASED,56,.5);
        if(Math.abs(position-songs[1].seconds()/2.)>1) throw new AssertionError("Seek");
        for(String key:new String[]{"LEFT","R","S"}) getActionMap().get(key).actionPerformed(null);
        if(model.song!=songs[0] || model.repeat!=1 || !model.shuffle) throw new AssertionError("Shortcuts");
        for(String key:new String[]{"R","R","S"}) getActionMap().get(key).actionPerformed(null);
        if(model.repeat!=0 || model.shuffle) throw new AssertionError("Reset");
        dispatch(37);
        if(canvas.showLyrics) throw new AssertionError("Lyrics toggle");
        dispatch(37);
        dispatch(202);
        if(canvas.media!=MediaOverlay.EMPTY || model.song.cover()!=null) throw new AssertionError("Stale media");
        dispatch(218);
        if(canvas.media!=media[0]) throw new AssertionError("First track media");
        for(var track:media){
            for(int i=0;i<track.lines().size();i++){
                long ms=track.lines().get(i).ms();
                if(track.index(ms)<i || track.index(ms-1)>=i) throw new AssertionError("Lyric timing");
            }
        }
        System.out.println("PASS: lyrics timing, toggle, track media reset");
        System.out.println("PASS: Swing pause click, seek drag, previous/next, repeat, shuffle");
    }
    public static void main(String[] args) throws Exception {
        ImageIO.setUseCache(false);
        SkinCanvas canvas=new SkinCanvas(new BluetoothView());
        double start=Double.parseDouble(args[9]);
        if(args[0].equals("preview")){
            canvas.verify();
            SwingUtilities.invokeAndWait(()->{
                try { new BluetoothPlayer(canvas,args).verifyInput(); }
                catch(Exception e){throw new IllegalStateException(e);}
            });
            try(var out=Files.newOutputStream(Path.of("bluetooth.png"))){
                ImageIO.write(canvas.frame(start,canvas.media.art()),"png",out);
            }
            return;
        }
        SwingUtilities.invokeLater(()->{
            try{
                var player=new BluetoothPlayer(canvas,args);
                var window=new JFrame("MIB STD2  ·  蓝牙音频  ·  P0478T  ·  模拟播放  ·  L 切换歌词");
                window.setDefaultCloseOperation(WindowConstants.DISPOSE_ON_CLOSE);
                window.setContentPane(player);
                window.pack();
                window.setLocationRelativeTo(null);
                window.setVisible(true);
                Timer timer=new Timer(33,e->player.tick());
                window.addWindowListener(new WindowAdapter(){
                    public void windowClosed(WindowEvent e){timer.stop();}
                });
                timer.start();
                System.out.println("MEDIA_BT_AUDIO_MAIN ready");
            }catch(Exception e){throw new IllegalStateException(e);}
        });
    }
}
