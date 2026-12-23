package io.github.salyys1.seasons.common.text;

import io.github.salyys1.seasons.common.task.TaskScheduler;
import io.papermc.paper.dialog.Dialog;
import io.papermc.paper.registry.data.dialog.ActionButton;
import io.papermc.paper.registry.data.dialog.DialogBase;
import io.papermc.paper.registry.data.dialog.action.DialogAction;
import io.papermc.paper.registry.data.dialog.body.DialogBody;
import io.papermc.paper.registry.data.dialog.type.DialogType;
import java.time.Duration;
import java.util.List;
import java.util.function.Consumer;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.event.ClickCallback;
import org.bukkit.entity.Player;

/** Short way to build the native dialogs of Minecraft 1.21.6 and later with buttons that run our own code. */
public final class DialogHelper {
    /** The server forgets a button after this time, so an abandoned dialog does not stay in memory. */
    private static final ClickCallback.Options ONE_CLICK =
            ClickCallback.Options.builder().uses(1).lifetime(Duration.ofMinutes(5)).build();

    private final TaskScheduler tasks;

    public DialogHelper(TaskScheduler tasks) {
        this.tasks = tasks;
    }

    /** Runs {@code action} on the player's thread. State may have changed since the dialog opened, so check it again. */
    public ActionButton createButton(Component label, Component tooltip, int width, Consumer<Player> action) {
        return ActionButton.builder(label).tooltip(tooltip).width(width)
                .action(DialogAction.customClick((response, audience) -> {
                    if (audience instanceof Player player) {
                        tasks.run(player, () -> action.accept(player));
                    }
                }, ONE_CLICK))
                .build();
    }

    /** @param columns buttons per row; the close button always has its own row below */
    public static void show(
            Player player, Component title, List<DialogBody> body, List<ActionButton> buttons, int columns, Component close) {
        ActionButton exit = ActionButton.builder(close).width(120).build();
        DialogBase base = DialogBase.builder(title).canCloseWithEscape(true).body(body).build();
        DialogType type = buttons.isEmpty()
                ? DialogType.notice(exit)
                : DialogType.multiAction(buttons).exitAction(exit).columns(columns).build();
        player.showDialog(Dialog.create(factory -> factory.empty().base(base).type(type)));
    }
}
