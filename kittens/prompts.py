"""Prompt navigation for `kittyx-scrollback --cmd`: selects the previous/next
shell prompt one at a time, scrolls it to the top of the screen and records it
in a user var read by the overlay. See README."""

from kitty.boss import Boss
from kittens.tui.handler import result_handler

# "<prompts from the last>:<prompt count>", read by kittyx-scrollback: keep the
# name and format in sync with it.
SELECTION_VAR = "kittyx_prompt"
# Shell integration mark that kitty writes at the start of a prompt line; the
# secondary prompt mark ("A;k=s") does not match.
PROMPT_MARK = "\x1b]133;A\x1b\\"


def main(args: list[str]) -> None:
    pass


class PromptScan:
    """Collects the absolute line number (0 = oldest scrollback line) of every
    prompt. With wrap markers kitty ends each physical line with a lone "\\r",
    so line numbers match the scroll positions."""

    def __init__(self) -> None:
        self.line = 0
        self.prompts: list[int] = []

    def __call__(self, piece: str) -> None:
        if piece == "\r":
            self.line += 1
        elif piece.startswith(PROMPT_MARK):
            self.prompts.append(self.line)


def read_selection(window, count: int) -> int:
    try:
        index, recorded = (int(x) for x in window.user_vars.get(SELECTION_VAR, "").split(":"))
    except ValueError:
        return 0
    # A new prompt means a command ran since: start again from the last prompt.
    return index if recorded == count and 0 <= index < count else 0


@result_handler(no_ui=True)
def handle_result(args: list[str], answer: str, target_window_id: int, boss: Boss) -> None:
    window = boss.window_id_map.get(target_window_id)
    if window is None:
        return
    action = args[1] if len(args) > 1 else "prev"
    screen = window.screen
    if not screen.is_main_linebuf():
        # Full-screen programs (editors, pagers) get the key, as with scroll_to_prompt.
        if len(args) > 2:
            window.send_key(args[2])
        return

    scan = PromptScan()
    screen.as_text_for_history_buf(scan, True, True)
    screen.as_text_non_visual(scan, True, True)
    count = len(scan.prompts)
    if not count:
        return

    index = read_selection(window, count)
    index += 1 if action == "prev" else -1
    index = max(0, min(count - 1, index))
    window.set_user_var(SELECTION_VAR, f"{index}:{count}")
    # Puts the prompt at the top of the screen; kitty clamps it within the scrollback.
    screen.scroll_to_absolute(screen.historybuf.count - scan.prompts[count - 1 - index])
