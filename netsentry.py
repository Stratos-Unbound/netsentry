import tkinter as tk
from tkinter import ttk, messagebox
import psutil


class NetworkTracker:
    REFRESH_MS = 2000

    def __init__(self, root):
        self.root = root
        self.root.title("NetSentry")
        self.root.geometry("900x520")
        self.root.minsize(700, 350)

        self.after_id = None
        self.previous_connections = set()

        self._build_ui()
        self._refresh()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self):
        header = ttk.Frame(self.root, padding=10)
        header.pack(fill="x")

        self.status_var = tk.StringVar(value="Starting…")
        ttk.Label(
            header,
            textvariable=self.status_var,
            font=("", 10, "bold"),
        ).pack(side="left")

        self.traffic_var = tk.StringVar(value="")
        ttk.Label(header, textvariable=self.traffic_var).pack(side="right")

        table_frame = ttk.Frame(self.root, padding=(10, 0, 10, 10))
        table_frame.pack(fill="both", expand=True)

        columns = ("process", "pid", "local", "remote", "status")
        self.table = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
        )

        headings = {
            "process": "Process",
            "pid": "PID",
            "local": "Local address",
            "remote": "Remote address",
            "status": "Connection state",
        }
        widths = {
            "process": 190,
            "pid": 75,
            "local": 190,
            "remote": 220,
            "status": 120,
        }

        for column in columns:
            self.table.heading(column, text=headings[column])
            self.table.column(column, width=widths[column], anchor="w")

        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=self.table.yview,
        )
        self.table.configure(yscrollcommand=scrollbar.set)

        self.table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        footer = ttk.Frame(self.root, padding=(10, 0, 10, 10))
        footer.pack(fill="x")

        ttk.Label(
            footer,
            text="Shows connection metadata for this computer; encrypted content is not inspected.",
            wraplength=850,
        ).pack(anchor="w")

    @staticmethod
    def _format_address(address):
        if not address:
            return "—"

        try:
            host, port = address
            return f"{host}:{port}"
        except (TypeError, ValueError):
            return str(address)

    @staticmethod
    def _format_bytes(value):
        units = ("B", "KB", "MB", "GB", "TB")
        amount = float(value)

        for unit in units:
            if amount < 1024 or unit == units[-1]:
                return f"{amount:.1f} {unit}"
            amount /= 1024

    def _process_name(self, pid):
        if pid is None:
            return "Unknown"

        try:
            return psutil.Process(pid).name()
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            return "Unavailable"

    def _connection_key(self, connection):
        return (
            connection.pid,
            self._format_address(connection.laddr),
            self._format_address(connection.raddr),
            connection.status,
            connection.family,
            connection.type,
        )

    def _get_connections(self):
        try:
            # Some operating systems require elevated privileges for full details.
            connections = psutil.net_connections(kind="inet")
        except (psutil.AccessDenied, OSError) as exc:
            self.status_var.set(f"Could not read connections: {exc}")
            return []

        rows = []
        for connection in connections:
            if not connection.laddr and not connection.raddr:
                continue

            rows.append(
                (
                    self._process_name(connection.pid),
                    str(connection.pid) if connection.pid is not None else "—",
                    self._format_address(connection.laddr),
                    self._format_address(connection.raddr),
                    connection.status or "—",
                    self._connection_key(connection),
                )
            )

        return rows

    def _refresh(self):
        if not self.root.winfo_exists():
            return

        try:
            counters = psutil.net_io_counters()
            self.traffic_var.set(
                f"Total sent: {self._format_bytes(counters.bytes_sent)}    "
                f"Total received: {self._format_bytes(counters.bytes_recv)}"
            )

            rows = self._get_connections()
            if rows:
                self.status_var.set(f"{len(rows)} connection(s) shown")
            elif not self.status_var.get().startswith("Could not read"):
                self.status_var.set("No active connections found")

            for item in self.table.get_children():
                self.table.delete(item)

            current_connections = set()
            for process, pid, local, remote, status, key in rows:
                current_connections.add(key)
                self.table.insert(
                    "",
                    "end",
                    values=(process, pid, local, remote, status),
                )

            self.previous_connections = current_connections

        except (psutil.Error, tk.TclError) as exc:
            self.status_var.set(f"Refresh error: {exc}")

        self.after_id = self.root.after(self.REFRESH_MS, self._refresh)

    def _on_close(self):
        if self.after_id is not None:
            try:
                self.root.after_cancel(self.after_id)
            except tk.TclError:
                pass
        self.root.destroy()


def main():
    root = tk.Tk()
    NetworkTracker(root)
    root.mainloop()


if __name__ == "__main__":
    main()
