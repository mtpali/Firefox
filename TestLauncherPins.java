import android.content.Context;
import android.content.Intent;
import android.content.pm.ShortcutInfo;
import android.content.pm.ShortcutManager;
import java.util.List;
import kotlin.Pair;
import org.mozilla.fenix.settings.LauncherPins;
import static org.mockito.Mockito.*;

public class TestLauncherPins {
    static final String APP = "com.firefoxblack.browser.v4.debug";
    static ShortcutInfo pin(String owner, String id, String address, boolean enabled, boolean website) {
        var intent = mock(Intent.class);
        when(intent.getAction()).thenReturn(Intent.ACTION_VIEW);
        when(intent.getDataString()).thenReturn(address);
        when(intent.hasCategory("mozilla.components.pwa.category.SHORTCUT")).thenReturn(website);
        var pin = mock(ShortcutInfo.class);
        when(pin.getIntent()).thenReturn(intent);
        when(pin.getId()).thenReturn(id);
        when(pin.getPackage()).thenReturn(owner);
        when(pin.getShortLabel()).thenReturn("Link");
        when(pin.isEnabled()).thenReturn(enabled);
        return pin;
    }
    public static void main(String[] args) {
        var app = mock(Context.class);
        var manager = mock(ShortcutManager.class);
        when(app.getPackageName()).thenReturn(APP);
        when(app.getSystemService(ShortcutManager.class)).thenReturn(manager);
        var url = "https://example.org/test?x=1#fragment";
        var pwa = "https://example.org/pwa/";
        var pins = List.of(
            pin(APP, "a", url, true, true), pin(APP, "b", url, true, true),
            pin(APP, pwa, null, true, false),
            pin(APP, "disabled", "https://disabled.example", false, true),
            pin("other.app", "foreign", "https://foreign.example", true, true),
            pin(APP, "not-site", "https://ignored.example", true, false),
            pin(APP, "unsafe", "file:///tmp/example", true, true)
        );
        when(manager.getPinnedShortcuts()).thenReturn(pins);
        var actual = LauncherPins.INSTANCE.current(app);
        if (!actual.equals(List.of(new Pair<>("Link", url), new Pair<>("Link", pwa)))) {
            throw new AssertionError(actual);
        }
        System.out.println("LauncherPins.current with mocked Android services: 7 input records, 2 expected links OK");
    }
}
