"""Run the actual Java code-field mapping with in-memory ViewStructure and IME doubles."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_pwa_focus import GECKO, method


@unittest.skipUnless((GECKO / 'Autofill.java').exists(), 'requires patched GeckoView')
class OtpMetadata(unittest.TestCase):
    def test_java_metadata(self):
        src = (GECKO / 'Autofill.java').read_text()
        view = (GECKO / 'GeckoView.java').read_text()
        self.assertIn('new java.util.LinkedHashMap<>', src)
        self.assertIn('assignCodePositions(mChildren.values());', src)
        self.assertIn('node.describeCode(structure);', src)
        parts = ('boolean isOneTimeCode()', 'private int codeLength()',
                 'private static void assignCodePositions(', 'private void describeCode(')
        body = '\n'.join(method(src, name) for name in parts)
        body = body.replace('android.text.InputType.', 'PlatformInputType.')
        editor = method(view, 'public InputConnection onCreateInputConnection(')
        editor = editor.replace('android.text.TextUtils.', 'TextUtils.')
        harness = HARNESS.replace('/*NODE*/', body).replace('/*EDITOR*/', editor)
        with tempfile.TemporaryDirectory() as work:
            Path(work, 'Metadata.java').write_text(harness)
            subprocess.run(['javac', 'Metadata.java'], cwd=work, check=True)
            result = subprocess.run(['java', '-ea', 'Metadata'], cwd=work, check=True,
                                    stdout=subprocess.PIPE, text=True)
            self.assertIn('passed', result.stdout)

    def test_otp_boundaries(self):
        src = (GECKO / 'Autofill.java').read_text()
        self.assertNotIn('"Process autofill for id=" + id + ", value="', src)
        self.assertIn('bundle.getBoolean("namedAppCode", false)', src)
        self.assertIn('setDataIsSensitive(true)', src)
        self.assertIn('Build.VERSION.SDK_INT >= Build.VERSION_CODES.P', src)


HARNESS = r"""
import java.util.*;
class Build {
  static class VERSION { static int SDK_INT=29; }
  static class VERSION_CODES { static final int P=28; }
}
class InputType {static final int NUMBER=1,PHONE=2;}
class PlatformInputType {static final int TYPE_CLASS_NUMBER=2,TYPE_CLASS_TEXT=1;}
class ViewStructure {
  String hint, label;
  boolean sensitive;
  int type, length=-1;
  void setAutofillHints(String[] names){assert names.length==1; hint=names[0];}
  void setHint(String name){label=name;}
  void setInputType(int kind){type=kind;}
  void setDataIsSensitive(boolean flag){sensitive=flag;}
  void setMaxTextLength(int n){length=n;}
}
class Autofill {
  static class Node {
    static final String CODE_HINT="SMS verification code";
    boolean enabled=true,mNamedAppCode=false;
    int mCodePosition, type;
    Map<String,String> attrs=new HashMap<>();
    Node(){attrs.put("autocomplete","section-a ONE-TIME-CODE");}
    String getAttribute(String k){return attrs.get(k);}
    String getTag(){return "input";}
    boolean getEnabled(){return enabled;}
    int getInputType(){return type;}
    /*NODE*/
    ViewStructure field(){var v=new ViewStructure();if(isOneTimeCode()) describeCode(v); return v;}
    static void describe(){
      Node n=new Node();
      n.attrs.put("maxlength","6"); n.attrs.put("inputmode","NUMERIC");
      for(int api:new int[]{26,27,28,29,37}){
        Build.VERSION.SDK_INT=api;
        var f=n.field();
        assert f.hint.equals("smsOTPCode") && f.sensitive && f.type==2;
        assert f.length==(api<28?-1:6) && f.label.equals(CODE_HINT);
      }
      n.attrs.remove("inputmode");
      assert n.field().type==1;
      for(int t:new int[]{1,2}){ n.type=t;assert n.field().type==2; }
      n.type=0; n.attrs.put("pattern","[0-9]*"); assert n.field().type==2;
      for(String bad:new String[]{"0","-1","x","99","999999999999"}) {
        n.attrs.put("maxlength",bad); assert n.field().length==-1;
      }
      for(String key:new String[]{"hidden","readonly"}) {
        n.attrs.put(key,""); assert n.field().hint==null; n.attrs.remove(key);
      }
      n.enabled=false; assert n.field().hint==null; n.enabled=true;
      n.attrs.clear(); assert n.field().hint==null;
      n.mNamedAppCode=true; assert n.field().hint.equals("smsOTPCode");
      n.attrs.put("autocomplete","off"); assert n.field().hint==null;
      for(int size=1;size<=9;size++){
        List<Node> group=new ArrayList<>();
        for(int i=0;i<size;i++){Node digit=new Node();digit.attrs.put("maxlength","1");group.add(digit);}
        assignCodePositions(group);
        for(int i=0;i<size;i++){
          String suffix=size>=2 && size<=8?String.valueOf(i+1):"";
          assert group.get(i).field().hint.equals("smsOTPCode"+suffix);
        }
      }
      for(String reason:new String[]{"missing","mixed","unrelated","disabled","optout","readonly","hidden"}){
        List<Node> fields=new ArrayList<>();
        for(int i=0;i<4;i++){Node digit=new Node();digit.attrs.put("maxlength","1");fields.add(digit);}
        var third=fields.get(2);
        switch(reason){
          case "missing" -> third.attrs.remove("maxlength");
          case "mixed" -> third.attrs.put("autocomplete","section-b one-time-code");
          case "unrelated" -> third.attrs.clear();
          case "disabled" -> third.enabled=false;
          case "optout" -> third.attrs.put("autocomplete","off");
          default -> third.attrs.put(reason,"");
        }
        assignCodePositions(fields);
        for(Node field:fields) assert field.mCodePosition==0;
      }
    }
  }
}
class InputConnection {}
class EditorInfo {String hintText;}
class TextUtils {static boolean isEmpty(String s){return s==null || s.isEmpty();}}
class Session {
  boolean code=true;
  Session getTextInput(){return this;}
  Session getAutofillSession(){return this;}
  boolean getFocused(){return code;}
  InputConnection onCreateInputConnection(EditorInfo x){return new InputConnection();}
}
public class Metadata {
  Session mSession=new Session();
  boolean mAutofillEnabled=true;
  boolean isAppCode(Session s,boolean b){return b;}
  /*EDITOR*/
  public static void main(String[] args) {
    Autofill.Node.describe();
    var m=new Metadata(); var e=new EditorInfo();
    m.onCreateInputConnection(e); assert e.hintText.equals(Autofill.Node.CODE_HINT);
    e.hintText="existing"; m.onCreateInputConnection(e); assert e.hintText.equals("existing");
    e.hintText=null; m.mSession.code=false; m.onCreateInputConnection(e);assert e.hintText==null;
    m.mSession.code=true; m.mAutofillEnabled=false; m.onCreateInputConnection(e); assert e.hintText==null;
    m.mSession=null;assert m.onCreateInputConnection(e)==null;
    System.out.println("passed");
  }
}
"""
