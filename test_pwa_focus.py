"""Compile the actual GeckoView focus methods with in-memory window and provider doubles."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_black5 import TREE

GECKO = TREE / 'mobile/android/geckoview/src/main/java/org/mozilla/geckoview'


def method(src, start):
    i = src.index(start)
    depth = 1
    j = src.index('{', i) + 1
    while depth:
        depth += int(src[j] == '{') - int(src[j] == '}')
        j += 1
    return src[i:j].replace('@NonNull ', '')


@unittest.skipUnless((GECKO / 'Autofill.java').exists(), 'requires patched GeckoView')
class AutofillWindows(unittest.TestCase):
    def test_java_handoff(self):
        view = (GECKO / 'GeckoView.java').read_text()
        autofill = (GECKO / 'Autofill.java').read_text()
        self.assertIn('if (node.isOneTimeCode())', autofill)
        self.assertIn('new String[] {"smsOTPCode"}', autofill)
        self.assertIn('resumeAppCodeAutofill();', method(view, 'public void setSession('))
        self.assertIn('mEnteredAppCodeId = -1;', method(view, 'GeckoSession releaseSession('))
        source = HARNESS.replace('/*NODE*/', method(autofill, 'boolean isOneTimeCode()'))
        source = source.replace('/*VIEW*/', '\n'.join(method(view, signature) for signature in (
            'private boolean isAppCode(', 'private boolean isSingleAppCode(',
            'public void onProvideAutofillVirtualStructure(', 'private boolean appWindowReady()',
            'private void resumeAppCodeAutofill()', 'public void onWindowFocusChanged(',
            'protected void onWindowVisibilityChanged(',
        )))
        source = source.replace('/*DELEGATE*/', '\n'.join(method(view, signature) for signature in (
            'private void ensureAutofillManager()', 'public void requestAppCode(', 'public void onNodeFocus(', 'public void onNodeBlur(',
            'public void onSessionStart(', 'public void onSessionCancel(',
        )))
        source = source.replace('/*DISPATCH*/', method(autofill, 'void onFocusChanged(')
                                .replace('@Nullable ', ''))
        with tempfile.TemporaryDirectory() as work:
            Path(work, 'GeckoView.java').write_text(source)
            subprocess.run(['javac', 'GeckoView.java'], cwd=work, check=True)
            result = subprocess.run(['java', '-ea', 'GeckoView'], cwd=work, check=True,
                                    stdout=subprocess.PIPE, text=True)
            self.assertIn('OK', result.stdout)

    def test_pwa_actors(self):
        for name in ['test_pwa_otp.cjs', 'test_autofill_windows.cjs']:
            subprocess.run(['node', Path(__file__).with_name(name), TREE / 'mobile/shared/actors/GeckoViewAutoFillChild.sys.mjs'
                            if name == 'test_pwa_otp.cjs' else TREE / 'mobile/shared'], check=True,
                           stdout=subprocess.PIPE)


HARNESS = r"""
import java.util.*;
import java.lang.ref.WeakReference;
class Rect {boolean empty; boolean isEmpty(){return empty;}}
class RectF {}
class GeckoBundle {
  String id="code"; boolean retry;
  String getString(String k){return id;}
  RectF getRectF(String k){return new RectF();}
  boolean getBoolean(String k,boolean fallback){return "requestAppCode".equals(k) && retry;}
}
class ViewStructure {
  String domain; int count; ViewStructure child;
  void setWebDomain(String d){domain=d;}
  int addChildCount(int n){int i=count; count+=n;return i;}
  ViewStructure newChild(int i){assert i==count-1;child=new ViewStructure();return child;}
}
class View {
  static int VISIBLE=0;
  boolean window=false, shown=true, focused=true, attached=true;
  int visibility=VISIBLE;
  public void onWindowFocusChanged(boolean b){window=b;}
  protected void onWindowVisibilityChanged(int v){visibility=v;}
  boolean isAttachedToWindow(){return attached;}
  boolean isShown(){return shown;}
  boolean isFocused(){return focused;}
  boolean hasWindowFocus(){return window;}
  int getWindowVisibility(){return visibility;}
}
class Log {
  static void w(String tag,String message){}
  static void d(String tag,String message){}
  static void e(String tag, String message, Exception e){throw new AssertionError(e);}}
class AutofillManager {
  List<Integer> ids=new ArrayList<>();
  void notifyViewEntered(View v, int id, Object bounds){ids.add(id);}
  void notifyViewExited(View v, int id){}
  int cancels,requests;
  void cancel(){cancels++;}
  void requestAutofill(View v,int id,Rect r){assert !r.isEmpty() && id==7;requests++;}
}
class Context {
  AutofillManager manager=new AutofillManager();
  AutofillManager getSystemService(Class<?> c){return manager;}
  Context getActivityContext(){return this;}
}
class Autofill {
  interface AppCodeDelegate { void requestAppCode(GeckoSession s, Node n, NodeData d); }
  static class Hint {static int PASSWORD=1;}
  static class Node {
    String hint="section-user ONE-TIME-CODE", origin="https://example.invalid", tag="input";
    boolean enabled=true, readonly=false, mNamedAppCode=false;
    String len="6";int fieldHint;
    Node other;
    String getAttribute(String k){return k.equals("maxlength")?len:k.equals("autocomplete")?hint:readonly?"":null;}
    int getHint(){return fieldHint;}
    Node getRoot(){return this;}
    Collection<Node> getChildren(){return other==null?List.of(this):List.of(this,other);}
    String getUuid(){return "code";}
    void setScreenRect(RectF r){}
    String getTag(){return tag;}
    String getDomain(){return origin;}
    boolean getEnabled(){return enabled;}
    /*NODE*/
  }
  static class Support {
    String LOGTAG="test"; boolean DEBUG=false;
    GeckoSession mGeckoSession;
    GeckoView.AndroidAutofillDelegate mDelegate;
    Session getAutofillSession(){return mGeckoSession.form;}
    /*DISPATCH*/
  }
  static class NodeData {int id=7; int getId(){return id;}}
  static class Session {
    Node focused = new Node();
    String document="doc";
    String getId(){return document;}
    boolean isEmpty(){return false;}
    void setFocus(Node n){focused=n;}
    Node getNode(String uuid){return "code".equals(uuid)?focused:null;}
    ViewStructure last;
    void fillViewStructure(View v,ViewStructure struct,int flags){last=struct;}
    void fillViewStructure(Node n,View v,ViewStructure struct,int flags){assert n==focused;last=struct;}
    NodeData data=new NodeData();
    Node getFocused(){return focused;}
    NodeData dataFor(Node n){return data;}
  }
}
class GeckoSessionSettings {
  static final int DISPLAY_MODE_BROWSER=0;
  int mode=2;
  boolean priv=false;
  int getDisplayMode(){return mode;}
  boolean getUsePrivateMode(){return priv;}
}
class GeckoSession {
  GeckoSessionSettings settings=new GeckoSessionSettings();
  Autofill.Session form=new Autofill.Session();
  Object delegate;
  Object getAutofillDelegate(){return delegate;}
  Autofill.Session getAutofillSession(){return form;}
  GeckoSessionSettings getSettings(){return settings;}
  void setFocused(boolean b){}
}
public class GeckoView extends View {
  String LOGTAG="test";
  Context fallback=new Context(), mActivityDelegate=new Context();
  Context getContext(){return fallback;}
  boolean mAutofillEnabled=true;
  int mEnteredAppCodeId=-1;
  GeckoSession mSession=new GeckoSession();
  AndroidAutofillDelegate mAutofillDelegate=new AndroidAutofillDelegate();
  GeckoView(){mSession.delegate=mAutofillDelegate;}
  /*VIEW*/
  WeakReference<Autofill.Session> mAutofillSession = new WeakReference<>(null);
  class AndroidAutofillDelegate implements Autofill.AppCodeDelegate {
    String mAppBeforeCode;
    Rect bounds=new Rect();
    AutofillManager mAutofillManager;
    boolean mDisabled=false;
    Rect displayRectForId(GeckoSession session, Autofill.Node node){return bounds;}
    /*DELEGATE*/
  }
  public static void main(String[] args) {
    for(int mode=1;mode<=3;mode++) {
      var v=new GeckoView();
      var s=v.mSession; s.settings.mode=mode;
      var f=s.form; var d=v.mAutofillDelegate;
      var seen=v.mActivityDelegate.manager.ids;
      d.onNodeFocus(s,f.focused,f.data);
      assert seen.isEmpty();
      v.onWindowFocusChanged(true);
      assert seen.equals(List.of(7));
      v.onWindowFocusChanged(false);
      v.onWindowFocusChanged(true);
      v.resumeAppCodeAutofill();
      assert seen.equals(List.of(7));
      v.onWindowFocusChanged(false);
      v.onWindowVisibilityChanged(8);
      v.onWindowVisibilityChanged(0);
      assert seen.equals(List.of(7));
      v.onWindowFocusChanged(true);
      assert seen.equals(List.of(7,7));
      d.onNodeBlur(s,f.focused,f.data);
      f.data.id++;
      v.resumeAppCodeAutofill();
      assert seen.equals(List.of(7,7,8));
      assert v.fallback.manager.ids.isEmpty();
      d.onSessionCancel(s); f.focused=null;
      v.resumeAppCodeAutofill();
      assert seen.size()==3;
    }
    for(int i=0;i<15;i++) {
      var v=new GeckoView(); var s=v.mSession; var n=s.form.focused;
      switch(i){
        case 0 -> s.settings.mode=0;
        case 1 -> s.settings.priv=true;
        case 2 -> v.attached=false;
        case 3 -> v.focused=false;
        case 4 -> v.shown=false;
        case 5 -> v.visibility=8;
        case 6 -> n.hint="not-one-time-code";
        case 7 -> n.origin="http://example.invalid";
        case 8 -> n.readonly=true;
        case 9 -> n.enabled=false;
        case 10 -> v.mAutofillEnabled=false;
        case 11 -> s.delegate=null;
        case 12 -> v.mSession=null;
        case 13 -> n.tag="textarea";
        case 14 -> n.hint=null;
      }
      v.onWindowFocusChanged(true);
      assert v.fallback.manager.ids.isEmpty() && v.mActivityDelegate.manager.ids.isEmpty():i;
    }
    for (int i=0;i<10;i++) {
      var v=new GeckoView();
      v.window=true;
      var s=v.mSession; var d=v.mAutofillDelegate; var f=s.form;
      if(i==1)s.settings.mode=0;
      if(i==2)s.settings.priv=true;
      var parent = new ViewStructure(); parent.count=2;
      var first = new Autofill.Node(); first.hint="tel";
      if(i==3)first.fieldHint=Autofill.Hint.PASSWORD;
      if(i==4)first.origin="http://example.invalid";
      d.onNodeFocus(s,first,f.data);
      d.onNodeBlur(s,first,f.data);
      if(i==5)f.focused.len="1";
      if(i==6)f.focused.other=new Autofill.Node();
      if(i==7)f.document="next";
      if(i==8)f.focused.origin="http://example.invalid";
      if(i==9)f.focused.hint="email";
      d.onNodeFocus(s,f.focused,f.data);
      assert d.mAutofillManager.cancels==(i==0?1:0):i;
      v.onProvideAutofillVirtualStructure(parent,0);
      assert v.mAutofillSession.get()==f;
      if(i==0||i==3||i==4||i==7) {
        assert parent.count==3 && parent.child==f.last && parent.domain.startsWith("https://");
      } else assert f.last==parent && parent.count==2:i;
      d.onNodeFocus(s,f.focused,f.data);
      assert d.mAutofillManager.cancels==(i==0?1:0);
    }
    for (int i=0;i<12;i++){
      var v=new GeckoView();v.window=true;
      var s=v.mSession;var d=v.mAutofillDelegate;var f=s.form;
      var dispatch=new Autofill.Support();dispatch.mGeckoSession=s;dispatch.mDelegate=d;
      d.onNodeFocus(s,f.focused,f.data);
      var msg=new GeckoBundle();msg.retry=true;
      switch(i){
        case 1 -> msg.retry=false;
        case 2 -> v.window=false;
        case 3 -> s.settings.priv=true;
        case 4 -> s.settings.mode=0;
        case 5 -> v.mAutofillEnabled=false;
        case 6 -> d.bounds.empty=true;
        case 7 -> v.mEnteredAppCodeId=-1;
        case 8 -> s.delegate=null;
        case 9 -> v.mSession=new GeckoSession();
        case 10 -> msg.id="missing";
        case 11 -> f.focused.hint="tel";
      }
      dispatch.onFocusChanged(msg);
      assert d.mAutofillManager.requests==(i==0?1:0):i;
      assert d.mAutofillManager.ids.size()==1;
    }
    var tab=new GeckoView();
    var s=tab.mSession; s.settings.mode=0;
    tab.mAutofillDelegate.onNodeFocus(s,s.form.focused,s.form.data);
    assert tab.fallback.manager.ids.equals(List.of(7));
    System.out.println("OK");
  }
}
"""
