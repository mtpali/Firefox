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
            'private boolean isAppCode(', 'private boolean appWindowReady()',
            'private void resumeAppCodeAutofill()', 'public void onWindowFocusChanged(',
            'protected void onWindowVisibilityChanged(',
        )))
        source = source.replace('/*DELEGATE*/', '\n'.join(method(view, signature) for signature in (
            'private void ensureAutofillManager()', 'public void onNodeFocus(', 'public void onNodeBlur(',
            'public void onSessionStart(', 'public void onSessionCancel(',
        )))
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
class Log {static void e(String tag, String message, Exception e){throw new AssertionError(e);}}
class AutofillManager {
  List<Integer> ids=new ArrayList<>();
  void notifyViewEntered(View v, int id, Object bounds){ids.add(id);}
  void notifyViewExited(View v, int id){}
  void cancel(){}
}
class Context {
  AutofillManager manager=new AutofillManager();
  AutofillManager getSystemService(Class<?> c){return manager;}
  Context getActivityContext(){return this;}
}
class Autofill {
  static class Node {
    String hint="section-user ONE-TIME-CODE", origin="https://example.invalid", tag="input";
    boolean enabled=true, readonly=false, mNamedAppCode=false;
    String getAttribute(String k){return k.equals("autocomplete")?hint:readonly?"":null;}
    String getTag(){return tag;}
    String getDomain(){return origin;}
    boolean getEnabled(){return enabled;}
    /*NODE*/
  }
  static class NodeData {int id=7; int getId(){return id;}}
  static class Session {
    Node focused = new Node();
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
  class AndroidAutofillDelegate {
    AutofillManager mAutofillManager;
    boolean mDisabled=false;
    Object displayRectForId(GeckoSession session, Autofill.Node node){return new Object();}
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
    var tab=new GeckoView();
    var s=tab.mSession; s.settings.mode=0;
    tab.mAutofillDelegate.onNodeFocus(s,s.form.focused,s.form.data);
    assert tab.fallback.manager.ids.equals(List.of(7));
    System.out.println("OK");
  }
}
"""
