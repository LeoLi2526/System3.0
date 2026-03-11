import threading
import time
import os, sys
from tkinter import Tk, Frame, Label, Text, Scrollbar, VERTICAL, RIGHT, Y, BOTH, LEFT, END, NSEW, S, E, W

# ensure the project root is on sys.path so imports like "workers.supervisor"
# work regardless of current working directory
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from workers.supervisor import SupervisorWorker


class DynamicUI:
    """A simple Tkinter-based dynamic interface that visualizes the
    state of the System 2.0 memo/reminder pipeline. It polls the
    SupervisorWorker for new output, then rearranges widgets according
    to priority and type.

    This module lives outside the existing system so that it does not
    modify any of the existing files; it can be run independently and
    submitted as the innovation for UIST 2026.
    """

    POLL_INTERVAL = 2000  # milliseconds

    def __init__(self, root: Tk):
        self.root = root
        self.root.title("System 2.0 Dynamic UI")
        self.supervisor = SupervisorWorker()

        # state containers
        self.last_results = []

        # build basic layout
        self._build_status_area()
        self._build_input_area()
        self._build_memo_area()
        self._build_conflicts_area()

        # start polling thread so that the UI remains responsive
        self.running = True
        self._start_poller()

    def _build_status_area(self):
        frame = Frame(self.root, bd=2, relief="sunken")
        frame.grid(row=0, column=0, columnspan=2, sticky=NSEW, padx=2, pady=2)
        self.status_label = Label(frame, text="状态：就绪", fg="green")
        self.status_label.pack(fill=BOTH)

    def _build_input_area(self):
        frame = Frame(self.root, bd=2, relief="groove")
        frame.grid(row=1, column=0, sticky=NSEW, padx=2, pady=2)
        Label(frame, text="输入文本：").pack(anchor=W)
        self.input_text = Text(frame, height=4, wrap="word")
        self.input_text.pack(fill=BOTH, expand=True)
        self.input_text.bind("<Return>", self._on_enter_pressed)

    def _build_memo_area(self):
        frame = Frame(self.root, bd=2, relief="groove")
        frame.grid(row=2, column=0, sticky=NSEW, padx=2, pady=2)
        Label(frame, text="备忘信息：").pack(anchor=W)
        self.memo_container = Frame(frame)
        self.memo_container.pack(fill=BOTH, expand=True)
        self.memo_scroll = Scrollbar(self.memo_container, orient=VERTICAL)
        self.memo_scroll.pack(side=RIGHT, fill=Y)
        self.memo_list = Text(
            self.memo_container,
            yscrollcommand=self.memo_scroll.set,
            state="disabled",
            wrap="word",
        )
        self.memo_list.pack(fill=BOTH, expand=True)
        self.memo_scroll.config(command=self.memo_list.yview)

    def _build_conflicts_area(self):
        frame = Frame(self.root, bd=2, relief="groove")
        frame.grid(row=2, column=1, sticky=NSEW, padx=2, pady=2)
        Label(frame, text="冲突提醒：").pack(anchor=W)
        self.conflict_list = Text(frame, height=10, state="disabled", wrap="word")
        self.conflict_list.pack(fill=BOTH, expand=True)

    def _on_enter_pressed(self, event):
        content = self.input_text.get("1.0", END).strip()
        if content:
            self.input_text.delete("1.0", END)
            threading.Thread(target=self._process_text, args=(content,)).start()
        return "break"  # prevent newline insertion in text widget

    def _process_text(self, text: str):
        self._set_status("处理文本...", "blue")
        try:
            # call into the existing system to get classification results
            extractor_dict, classified = self.supervisor.extract_and_classify(text_input=text)
            # in a real deployment, conflict analysis would be triggered by
            # the MemoExtractionWorker/ConflictReminderWorker; for the
            # purposes of this UI we simulate by inspecting results here.
            self._update_memo_area(classified)
            self._analyze_conflicts(classified)
        except Exception as e:
            self._set_status(f"错误: {e}", "red")
        finally:
            self._set_status("就绪", "green")

    def _set_status(self, message: str, color: str = "black"):
        # schedule on main thread
        self.root.after(0, lambda: self.status_label.config(text=f"状态：{message}", fg=color))

    def _update_memo_area(self, items):
        # dynamic prioritization: sort by a fake "priority" field if present
        sorted_items = sorted(items, key=lambda i: i.get("priority", 0), reverse=True)
        lines = []
        for item in sorted_items:
            desc = item.get("source_description", {}).get("details", "(无详情)")
            worker = item.get("worker_type", "未知")
            conf = item.get("confidence", 0)
            # make urgent items visually prominent
            color = "red" if item.get("priority", 0) > 5 else "black"
            lines.append(f"[{worker}] {desc} (置信度 {conf})\n", color)

        def redraw():
            self.memo_list.config(state="normal")
            self.memo_list.delete("1.0", END)
            for text, color in lines:
                self.memo_list.insert(END, text)
                self.memo_list.tag_add(color, "end-1c linestart", "end-1c lineend")
                self.memo_list.tag_config(color, foreground=color)
            self.memo_list.config(state="disabled")

        self.root.after(0, redraw)

    def _analyze_conflicts(self, items):
        # placeholder conflict analysis: identical dates
        seen = {}
        conflicts = []
        for item in items:
            date = item.get("source_start_time")
            if date:
                if date in seen:
                    conflicts.append((seen[date], item))
                else:
                    seen[date] = item
        text = ""
        for a, b in conflicts:
            text += f"冲突: {a.get('source_description', {}).get('details')} 与 {b.get('source_description', {}).get('details')}\n"

        def redraw_conf():
            self.conflict_list.config(state="normal")
            self.conflict_list.delete("1.0", END)
            self.conflict_list.insert(END, text or "无冲突");
            if conflicts:
                self.conflict_list.tag_config("conf", foreground="red", font=(None, 12, "bold"))
                self.conflict_list.tag_add("conf", "1.0", "end")
            self.conflict_list.config(state="disabled")

        self.root.after(0, redraw_conf)

    def _poll(self):
        if not self.running:
            return
        # in a real system this would check a shared store / log file
        # for new events. Here we simply reschedule itself.
        self.root.after(self.POLL_INTERVAL, self._poll)

    def _start_poller(self):
        self.root.after(self.POLL_INTERVAL, self._poll)

    def stop(self):
        self.running = False


if __name__ == "__main__":
    try:
        root = Tk()
    except Exception as e:
        print("无法启动Tkinter界面，可能没有可用的显示(Display)环境。请确保在具有图形界面的终端中运行，或设置$DISPLAY。")
        print(f"详细错误: {e}")
        sys.exit(1)

    # make grid expand
    for r in range(3):
        root.rowconfigure(r, weight=1)
    for c in range(2):
        root.columnconfigure(c, weight=1)

    ui = DynamicUI(root)
    try:
        root.mainloop()
    except KeyboardInterrupt:
        ui.stop()
