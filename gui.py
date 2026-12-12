# CIS 117 Final Project - AI Coding Practice Coach
# Maksim Lukoianov
# Tkinter screens for learning, taking quizzes, and reviewing saved results.
"""Display the Coding Practice Coach desktop application."""

import queue
import sqlite3
import threading
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

from ai_service import GeminiService
from database import Database
from quiz import grade_quiz

TOPICS: list = [
    "Python Functions", "Loops and Conditionals", "Lists and Tuples",
    "Dictionaries and Sets", "Object-Oriented Programming", "Recursion",
    "File I/O and Exceptions", "SQL and SQLite",
]
DIFFICULTIES: list = ["Beginner", "Intermediate", "Advanced"]

BACKGROUND: str = "#F3F6FC"
WHITE: str = "#FFFFFF"
BLUE: str = "#2454C7"
TEXT: str = "#1F2937"
MUTED: str = "#5C667A"


class CoachApp(tk.Tk):
    """The main window and four parts of the learning application."""

    def __init__(self) -> None:
        """Create the main window and prepare the application data."""
        super().__init__()
        self.title("AI Coding Practice Coach")
        self.geometry("980x750")
        self.minsize(780, 590)
        self.configure(bg=BACKGROUND)

        self.database = Database()
        self.messages = queue.Queue()
        self.busy: bool = False
        self.topic: str = TOPICS[0]
        self.difficulty: str = DIFFICULTIES[0]
        self.lesson: str = ""
        self.questions: list = []
        self.answers: list = []
        self.question_index: int = 0
        self.result: dict = {}
        self.saved: bool = False

        # The header and bottom buttons stay visible when long text scrolls.
        header = tk.Frame(self, bg=WHITE)
        header.pack(fill="x")
        tk.Label(header, text="</>  AI Coding Practice Coach", bg=WHITE,
                 fg=BLUE, font=("Segoe UI", 17, "bold")).pack(
                     side="left", padx=24, pady=17)
        tk.Button(header, text="History", command=self.show_history,
                  bg=WHITE, relief="flat").pack(side="right", padx=15)
        tk.Button(header, text="Home", command=self.show_home,
                  bg=WHITE, relief="flat").pack(side="right")

        self.footer = tk.Frame(self, bg=BACKGROUND)
        self.footer.pack(side="bottom", fill="x", padx=26, pady=18)
        self.content = tk.Frame(self, bg=BACKGROUND)
        self.content.pack(fill="both", expand=True, padx=26, pady=16)

        self.show_home()
        self.after(100, self.check_messages)

    def show_page(self, title: str, subtitle: str) -> None:
        """Clear the current page and draw a heading for the new one."""
        for widget in self.content.winfo_children():
            widget.destroy()
        for widget in self.footer.winfo_children():
            widget.destroy()

        tk.Label(self.content, text=title, bg=BACKGROUND, fg=TEXT,
                 font=("Segoe UI", 21, "bold")).pack(anchor="w")
        tk.Label(self.content, text=subtitle, bg=BACKGROUND, fg=MUTED,
                 wraplength=850, font=("Segoe UI", 10)).pack(
                     anchor="w", pady=(5, 18))

    def add_button(self, label: str, action, primary: bool = False) -> None:
        """Add a button to the permanent bottom navigation area."""
        tk.Button(self.footer, text=label, command=action,
                  bg=BLUE if primary else WHITE,
                  fg=WHITE if primary else TEXT,
                  activebackground="#173C94" if primary else "#E9EEF8",
                  font=("Segoe UI", 10), relief="flat", padx=18,
                  pady=11, cursor="hand2").pack(side="left", padx=(0, 10))

    def text_box(self, text: str) -> None:
        """Show long lesson or review text in a scrollable read-only widget."""
        frame = tk.Frame(self.content, bg=WHITE)
        frame.pack(fill="both", expand=True)
        scrollbar = ttk.Scrollbar(frame)
        scrollbar.pack(side="right", fill="y")
        box = tk.Text(frame, wrap="word", font=("Consolas", 11),
                      bg=WHITE, fg=TEXT, relief="flat", padx=18, pady=15,
                      yscrollcommand=scrollbar.set)
        box.pack(side="left", fill="both", expand=True)
        scrollbar.configure(command=box.yview)
        box.insert("1.0", text)
        box.configure(state="disabled")

    def show_home(self) -> None:
        """Let the user select the topic and difficulty for a lesson."""
        if self.busy:
            return
        self.show_page("Learn Python. Check what you know.",
                       "Choose a topic, study a lesson, then take a five-question quiz.")
        panel = tk.Frame(self.content, bg=WHITE, padx=24, pady=26)
        panel.pack(fill="x")

        tk.Label(panel, text="Programming topic", bg=WHITE,
                 fg=TEXT).grid(row=0, column=0, sticky="w", pady=(0, 8))
        tk.Label(panel, text="Difficulty", bg=WHITE,
                 fg=TEXT).grid(row=0, column=1, sticky="w", pady=(0, 8))
        self.topic_choice = tk.StringVar(value=self.topic)
        self.difficulty_choice = tk.StringVar(value=self.difficulty)
        ttk.Combobox(panel, textvariable=self.topic_choice, values=TOPICS,
                     state="readonly", width=37).grid(
                         row=1, column=0, sticky="ew", padx=(0, 16))
        ttk.Combobox(panel, textvariable=self.difficulty_choice,
                     values=DIFFICULTIES, state="readonly", width=25).grid(
                         row=1, column=1, sticky="ew")
        panel.columnconfigure(0, weight=1)
        panel.columnconfigure(1, weight=1)

        tk.Label(panel, text="Powered by Gemini. Quiz results are saved locally.",
                 bg=WHITE, fg=MUTED).grid(row=2, column=0,
                                         columnspan=2, sticky="w", pady=(25, 0))
        self.add_button("Generate lesson", self.start_lesson, primary=True)
        self.add_button("Saved results", self.show_history)

    def show_loading(self, message: str) -> None:
        """Display a loading message while Gemini is generating content."""
        self.busy = True
        self.show_page("Generating content...", message)
        progress = ttk.Progressbar(self.content, mode="indeterminate", length=450)
        progress.pack(pady=60)
        progress.start(12)
        tk.Label(self.content, text="Temporary server errors are retried automatically.",
                 bg=BACKGROUND, fg=MUTED).pack()

    def start_lesson(self) -> None:
        """Save the user's choices and request a Gemini-generated lesson."""
        self.topic = self.topic_choice.get()
        self.difficulty = self.difficulty_choice.get()
        self.lesson = ""
        self.questions = []
        self.answers = []
        self.result = {}
        self.saved = False
        self.start_request("lesson")

    def start_request(self, kind: str) -> None:
        """Call Gemini on another thread so the GUI stays responsive."""
        if kind == "lesson":
            self.show_loading(f"Preparing a {self.difficulty.lower()} lesson about {self.topic}.")
        else:
            self.show_loading("Preparing five quiz questions about your lesson.")

        # The worker sends its result back to Tkinter through a queue.
        def worker() -> None:
            """Run the requested Gemini operation and report its result."""
            try:
                service = GeminiService()
                if kind == "lesson":
                    result = service.generate_lesson(self.topic, self.difficulty)
                else:
                    result = service.generate_quiz(
                        self.topic, self.difficulty, self.lesson
                    )
                self.messages.put((kind, result))
            except Exception as error:
                self.messages.put(("error", str(error)))

        threading.Thread(target=worker, daemon=True).start()

    def check_messages(self) -> None:
        """Check for Gemini responses and update the window safely."""
        try:
            while True:
                kind, value = self.messages.get_nowait()
                self.busy = False
                if kind == "lesson":
                    self.lesson = value
                    self.show_lesson()
                elif kind == "quiz":
                    self.questions = value
                    self.answers = [-1] * len(self.questions)
                    self.question_index = 0
                    self.show_question()
                else:
                    messagebox.showerror("Gemini error", value)
                    if self.lesson:
                        self.show_lesson()
                    else:
                        self.show_home()
        except queue.Empty:
            pass

        self.after(100, self.check_messages)

    def show_lesson(self) -> None:
        """Show the generated lesson and offer a quiz on the material."""
        self.show_page(f"Learn: {self.topic}", f"Difficulty: {self.difficulty}")
        self.text_box(self.lesson)
        self.add_button("Take the five-question quiz",
                        lambda: self.start_request("quiz"), primary=True)
        self.add_button("Back", self.show_home)

    def show_question(self) -> None:
        """Display the current multiple-choice question and its answers."""
        number: int = self.question_index
        question: dict = self.questions[number]
        self.show_page(f"Question {number + 1} of {len(self.questions)}",
                       f"{self.topic}  •  {self.difficulty}")

        panel = tk.Frame(self.content, bg=WHITE, padx=23, pady=24)
        panel.pack(fill="both", expand=True)
        tk.Label(panel, text=question["question"], bg=WHITE, fg=TEXT,
                 font=("Segoe UI", 13, "bold"), wraplength=740,
                 justify="left").pack(anchor="w", pady=(0, 18))

        self.choice = tk.IntVar(value=self.answers[number])
        for index, option in enumerate(question["options"]):
            tk.Radiobutton(panel, text=f"{chr(65 + index)}. {option}",
                           variable=self.choice, value=index, bg=WHITE,
                           fg=TEXT, selectcolor=WHITE, anchor="w",
                           wraplength=740, justify="left",
                           font=("Segoe UI", 11)).pack(anchor="w", pady=8)

        if number > 0:
            self.add_button("Previous", self.previous_question)
        label = "Submit quiz" if number == len(self.questions) - 1 else "Next question"
        self.add_button(label, self.next_question, primary=True)

    def previous_question(self) -> None:
        """Keep the selected answer and go to the previous question."""
        self.answers[self.question_index] = self.choice.get()
        self.question_index -= 1
        self.show_question()

    def next_question(self) -> None:
        """Save the answer and either advance or submit the completed quiz."""
        answer: int = self.choice.get()
        if answer == -1:
            messagebox.showinfo("Select an answer", "Choose an answer to continue.")
            return
        self.answers[self.question_index] = answer

        if self.question_index < len(self.questions) - 1:
            self.question_index += 1
            self.show_question()
        else:
            self.finish_quiz()

    def finish_quiz(self) -> None:
        """Grade in Python and save the complete attempt to SQLite."""
        self.result = grade_quiz(self.questions, self.answers)
        try:
            self.database.save_session(
                self.topic, self.difficulty, self.lesson, self.questions,
                self.answers, self.result["score"]
            )
            self.saved = True
        except (ValueError, sqlite3.Error, OSError) as error:
            self.saved = False
            messagebox.showerror("Database error", f"Could not save the quiz: {error}")
        self.show_results()

    def review_text(self, result: dict) -> str:
        """Format each question, the chosen answer, and the explanation."""
        lines: list = []
        for number, review in enumerate(result["reviews"], start=1):
            selected: int = review["selected_index"]
            chosen = review["options"][selected] if selected >= 0 else "Not answered"
            correct = review["options"][review["correct_index"]]
            label = "CORRECT" if review["is_correct"] else "INCORRECT"
            lines.extend([
                f"{number}. {review['question']}",
                f"Your answer: {chosen}",
                f"Correct answer: {correct}  ({label})",
                f"Explanation: {review['explanation']}", "",
            ])
        return "\n".join(lines)

    def show_results(self) -> None:
        """Show the quiz score and feedback for every question."""
        saved: str = "Saved to SQLite" if self.saved else "Not saved"
        self.show_page("Your quiz results",
                       f"{self.topic}  •  {self.difficulty}  •  {saved}")
        score: int = self.result["score"]
        total: int = self.result["total"]
        tk.Label(self.content, text=f"{score} / {total}  ({score * 100 // total}%)",
                 bg=BACKGROUND, fg=BLUE,
                 font=("Segoe UI", 23, "bold")).pack(anchor="w", pady=(0, 12))
        self.text_box(self.review_text(self.result))
        self.add_button("Practice another topic", self.show_home, primary=True)
        self.add_button("View history", self.show_history)

    def show_history(self) -> None:
        """List past quiz attempts from the SQLite database."""
        if self.busy:
            return
        self.show_page("Learning history", "Select an attempt to review it.")
        columns = ("date", "topic", "difficulty", "score")
        tree = ttk.Treeview(self.content, columns=columns,
                            show="headings", height=12)
        for column, title, width in [
            ("date", "Date", 190), ("topic", "Topic", 270),
            ("difficulty", "Difficulty", 130), ("score", "Score", 90),
        ]:
            tree.heading(column, text=title)
            tree.column(column, width=width, anchor="w")
        tree.pack(fill="both", expand=True)

        try:
            for session in self.database.list_sessions():
                stamp = datetime.fromisoformat(session["created_at"])
                date = stamp.astimezone().strftime("%b %d, %Y %I:%M %p")
                tree.insert("", "end", iid=str(session["id"]), values=(
                    date, session["topic"], session["difficulty"],
                    f"{session['score']}/{session['total']}",
                ))
        except (ValueError, sqlite3.Error) as error:
            messagebox.showerror("Database error", str(error))

        def open_selected(event=None) -> None:
            """Open the selected saved attempt."""
            selected = tree.selection()
            if selected:
                self.show_saved_session(int(selected[0]))
            else:
                messagebox.showinfo("Choose an attempt", "Select a row first.")

        tree.bind("<Double-1>", open_selected)
        self.add_button("Review selected", open_selected, primary=True)
        self.add_button("Back to home", self.show_home)

    def show_saved_session(self, session_id: int) -> None:
        """Display a previously saved lesson, quiz answers, and score."""
        try:
            session: dict = self.database.get_session(session_id)
            if not session:
                messagebox.showwarning("Not found", "That saved session was not found.")
                return
            result: dict = grade_quiz(session["questions"], session["answers"])
        except (ValueError, sqlite3.Error, KeyError) as error:
            messagebox.showerror("Unable to load attempt", str(error))
            return

        self.show_page(f"Saved lesson: {session['topic']}",
                       f"{session['difficulty']}  •  Score: {session['score']}/{session['total']}")
        tabs = ttk.Notebook(self.content)
        tabs.pack(fill="both", expand=True)
        lesson_tab = tk.Frame(tabs, bg=WHITE)
        review_tab = tk.Frame(tabs, bg=WHITE)
        tabs.add(lesson_tab, text="Lesson")
        tabs.add(review_tab, text="Quiz review")

        # A separate simple text widget for each tab.
        for parent, text in [(lesson_tab, session["lesson"]),
                             (review_tab, self.review_text(result))]:
            scrollbar = ttk.Scrollbar(parent)
            scrollbar.pack(side="right", fill="y")
            box = tk.Text(parent, wrap="word", font=("Consolas", 10),
                          relief="flat", padx=15, pady=15,
                          yscrollcommand=scrollbar.set)
            box.pack(side="left", fill="both", expand=True)
            scrollbar.configure(command=box.yview)
            box.insert("1.0", text)
            box.configure(state="disabled")

        self.add_button("Back to history", self.show_history, primary=True)
