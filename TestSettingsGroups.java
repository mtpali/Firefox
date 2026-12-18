import android.content.Context;
import androidx.preference.Preference;
import androidx.preference.PreferenceCategory;
import java.util.ArrayList;
import java.util.List;
import kotlin.Unit;
import org.mockito.ArgumentCaptor;
import org.mozilla.fenix.R;
import org.mozilla.fenix.settings.BlackGroups;
import static org.mockito.Mockito.*;

/** Exercise the compiled Fenix class with AndroidX widgets mocked at the boundary. */
public class TestSettingsGroups {
    static Preference.OnPreferenceClickListener listener(Preference header) {
        var captured = ArgumentCaptor.forClass(Preference.OnPreferenceClickListener.class);
        verify(header).setOnPreferenceClickListener(captured.capture());
        return captured.getValue();
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        // AGP's compile-only R.jar has zero placeholders, each name must be distinct.
        if (R.string.black_group_browser == 0) {
            int id = 1;
            for (var field : R.string.class.getDeclaredFields()) {
                if (field.getName().startsWith("black_")) field.setInt(null, id++);
            }
        }
        var parent = mock(PreferenceCategory.class);
        var context = mock(Context.class);
        when(parent.getContext()).thenReturn(context);
        when(context.getString(anyInt())).thenReturn("Section");
        var loads = new ArrayList<Integer>();
        var profile = mock(Preference.class);
        var browser = mock(Preference.class);
        var headers = new ArrayList<Preference>();
        BlackGroups groups;
        try (var construction = mockConstruction(Preference.class)) {
            groups = new BlackGroups(parent, (owner, key) -> {
                loads.add(key);
                return Unit.INSTANCE;
            });
            headers.addAll(construction.constructed());
        }
        if (headers.size() != 4 || !loads.isEmpty()) throw new AssertionError("Eager section loading");
        verify(parent, times(4)).addPreference(any(Preference.class));
        for (int i = 0; i < headers.size(); i++) {
            var order = ArgumentCaptor.forClass(Integer.class);
            var header = headers.get(i);
            verify(header).setOrder(order.capture());
            if (order.getValue() != i * 100) throw new AssertionError(order.getValue());
            when(header.getOrder()).thenReturn(order.getValue());
        }
        var listeners = headers.stream().map(TestSettingsGroups::listener).toList();
        listeners.get(0).onPreferenceClick(headers.get(0));
        listeners.get(1).onPreferenceClick(headers.get(1));
        // Profile preferences finish warming up after the browser section opens.
        groups.add(profile, R.string.black_profiles);
        groups.add(browser, R.string.black_agent);
        verify(profile).setVisible(false);
        verify(profile, never()).setVisible(true);
        verify(browser).setVisible(true);
        verify(profile).setOrder(1);
        verify(browser).setOrder(101);
        listeners.get(0).onPreferenceClick(headers.get(0));
        verify(browser).setVisible(false);
        verify(profile).setVisible(true);
        listeners.get(0).onPreferenceClick(headers.get(0));
        verify(profile, times(2)).setVisible(false);
        for (int pass = 0; pass < 3; pass++) {
            for (int index = 0; index < 4; index++) listeners.get(index).onPreferenceClick(headers.get(index));
        }
        if (!loads.equals(List.of(R.string.black_group_profiles, R.string.black_group_browser,
                R.string.black_group_phone, R.string.black_group_backup))) {
            throw new AssertionError("Unexpected group requests " + loads);
        }
        int[] actions = { R.string.black_full_save, R.string.black_full_load, R.string.black_previous,
            R.string.black_single_save, R.string.black_single_load };
        for (int i = 0; i < actions.length; i++) {
            var row = mock(Preference.class);
            groups.add(row, actions[i]);
            verify(row).setVisible(true);
            verify(row).setOrder(301 + i);
        }
        System.out.println("Five backup actions, four headers, lazy creation once per section, late completion and toggling OK");
    }
}
