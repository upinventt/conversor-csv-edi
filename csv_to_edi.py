import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import csv
import os
import json
import datetime
from pathlib import Path


# ─── EDI BUILDER ────────────────────────────────────────────────────────────

def csv_to_edi_x12(rows, headers, config):
    """Converte linhas CSV para formato EDI X12."""
    sep     = config.get("element_separator", "*")
    seg_end = config.get("segment_terminator", "~")
    sub_sep = config.get("sub_element_separator", ">")
    sender_id  = config.get("sender_id",   "SENDER000000000")
    receiver_id = config.get("receiver_id","RECEIVER0000000")
    gs_sender  = config.get("gs_sender",   "SENDER")
    gs_receiver = config.get("gs_receiver","RECEIVER")
    doc_type   = config.get("document_type","850")

    now = datetime.datetime.now()
    date6  = now.strftime("%y%m%d")
    date8  = now.strftime("%Y%m%d")
    time4  = now.strftime("%H%M")
    ctrl   = config.get("control_number", "000000001")

    lines = []

    # ISA – Interchange Control Header
    lines.append(sep.join([
        "ISA","00","          ","00","          ",
        "ZZ", sender_id.ljust(15),
        "ZZ", receiver_id.ljust(15),
        date6, time4, sub_sep, "00501",
        ctrl.zfill(9), "0", "T", sub_sep
    ]) + seg_end)

    # GS – Functional Group Header
    lines.append(sep.join([
        "GS", doc_type, gs_sender, gs_receiver,
        date8, time4, "1", "X", "005010"
    ]) + seg_end)

    seg_count = 0
    for idx, row in enumerate(rows, start=1):
        st_ctrl = str(idx).zfill(4)

        # ST – Transaction Set Header
        lines.append(sep.join(["ST", doc_type, st_ctrl]) + seg_end)
        seg_count += 1

        # BEG (genérico)
        ref = row.get(headers[0], str(idx)) if headers else str(idx)
        lines.append(sep.join(["BEG", "00", "SA", ref, "", date8]) + seg_end)
        seg_count += 1

        # N9 – para cada campo do CSV como referência
        for h in headers:
            val = row.get(h, "")
            if val:
                lines.append(sep.join(["N9", h[:3].upper(), val]) + seg_end)
                seg_count += 1

        # SE – Transaction Set Trailer
        inner = seg_count + 1          # conta o próprio SE
        lines.append(sep.join(["SE", str(inner + 1), st_ctrl]) + seg_end)
        seg_count = 0

    # GE – Functional Group Trailer
    lines.append(sep.join(["GE", str(len(rows)), "1"]) + seg_end)
    # IEA – Interchange Control Trailer
    lines.append(sep.join(["IEA", "1", ctrl.zfill(9)]) + seg_end)

    return "\n".join(lines)


def csv_to_edi_edifact(rows, headers, config):
    """Converte linhas CSV para formato EDIFACT."""
    sep     = config.get("element_separator", "+")
    seg_end = config.get("segment_terminator", "'")
    sub_sep = config.get("sub_element_separator", ":")
    sender_id  = config.get("sender_id",   "SENDER")
    receiver_id = config.get("receiver_id","RECEIVER")
    msg_type   = config.get("document_type","ORDERS")

    now = datetime.datetime.now()
    dtm = now.strftime("%y%m%d%H%M")
    ctrl = config.get("control_number","1")

    lines = []

    # UNB – Interchange Header
    lines.append(f"UNB{sep}UNOA{sub_sep}3{sep}{sender_id}{sep}{receiver_id}{sep}{dtm}{sep}{ctrl}{seg_end}")

    for idx, row in enumerate(rows, start=1):
        # UNH
        lines.append(f"UNH{sep}{idx}{sep}{msg_type}{sub_sep}D{sub_sep}96A{sub_sep}UN{seg_end}")

        # BGM
        ref = row.get(headers[0], str(idx)) if headers else str(idx)
        lines.append(f"BGM{sep}220{sep}{ref}{sep}9{seg_end}")

        # DTM
        lines.append(f"DTM{sep}137{sub_sep}{now.strftime('%Y%m%d')}{sub_sep}102{seg_end}")

        # LIN por campo
        for ln, h in enumerate(headers, start=1):
            val = row.get(h, "")
            if val:
                lines.append(f"LIN{sep}{ln}{sep}{sep}{h[:3].upper()}{sub_sep}{val}{seg_end}")

        # UNT
        lines.append(f"UNT{sep}{len(headers)+3}{sep}{idx}{seg_end}")

    # UNZ
    lines.append(f"UNZ{sep}{len(rows)}{sep}{ctrl}{seg_end}")

    return "\n".join(lines)


def csv_to_edi_custom(rows, headers, config):
    """Formato personalizado: cada linha CSV vira um segmento."""
    sep     = config.get("element_separator", "|")
    seg_end = config.get("segment_terminator", "\n")
    prefix  = config.get("segment_prefix", "SEG")

    lines = []
    lines.append(f"HDR{sep}CSV_TO_EDI{sep}{datetime.datetime.now().isoformat()}{seg_end}")
    lines.append(f"COL{sep}{sep.join(headers)}{seg_end}")

    for row in rows:
        vals = [row.get(h, "") for h in headers]
        lines.append(f"{prefix}{sep}{sep.join(vals)}{seg_end}")

    lines.append(f"TRL{sep}{len(rows)}{seg_end}")
    return "".join(lines)


FORMATS = {
    "X12 (ANSI)":  csv_to_edi_x12,
    "EDIFACT":     csv_to_edi_edifact,
    "Personalizado": csv_to_edi_custom,
}


# ─── GUI ────────────────────────────────────────────────────────────────────

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("CSV → EDI Converter")
        self.geometry("900x680")
        self.configure(bg="#1a1a2e")
        self.resizable(True, True)

        self.csv_path  = tk.StringVar()
        self.edi_path  = tk.StringVar()
        self.fmt_var   = tk.StringVar(value="X12 (ANSI)")
        self.sep_var   = tk.StringVar(value="*")
        self.term_var  = tk.StringVar(value="~")
        self.sub_var   = tk.StringVar(value=">")
        self.sender_var   = tk.StringVar(value="SENDER000000000")
        self.receiver_var = tk.StringVar(value="RECEIVER0000000")
        self.doctype_var  = tk.StringVar(value="850")
        self.ctrl_var     = tk.StringVar(value="000000001")

        self._rows    = []
        self._headers = []

        self._build_ui()

    # ── UI ──────────────────────────────────────────────────────────────────

    def _build_ui(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TLabel",      background="#1a1a2e", foreground="#e0e0ff", font=("Segoe UI", 10))
        style.configure("TButton",     background="#16213e", foreground="#00d4ff", font=("Segoe UI", 10, "bold"), borderwidth=0)
        style.map("TButton",           background=[("active","#0f3460")])
        style.configure("TFrame",      background="#1a1a2e")
        style.configure("TLabelframe", background="#16213e", foreground="#00d4ff", font=("Segoe UI", 10, "bold"))
        style.configure("TLabelframe.Label", background="#1a1a2e", foreground="#00d4ff")
        style.configure("TEntry",      fieldbackground="#0f3460", foreground="#e0e0ff", insertcolor="#00d4ff")
        style.configure("TCombobox",   fieldbackground="#0f3460", foreground="#e0e0ff", selectbackground="#16213e")
        style.configure("TNotebook",   background="#1a1a2e")
        style.configure("TNotebook.Tab", background="#16213e", foreground="#00d4ff", padding=[12,4])
        style.map("TNotebook.Tab",     background=[("selected","#0f3460")])

        # Título
        header = tk.Frame(self, bg="#0f3460", pady=12)
        header.pack(fill="x")
        tk.Label(header, text="⇄  CSV → EDI  Converter",
                 bg="#0f3460", fg="#00d4ff",
                 font=("Segoe UI", 18, "bold")).pack()
        tk.Label(header, text="Converta arquivos CSV para formatos EDI padrão",
                 bg="#0f3460", fg="#8888cc",
                 font=("Segoe UI", 9)).pack()

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=12, pady=8)

        tab1 = ttk.Frame(nb); nb.add(tab1, text="  📂  Arquivos  ")
        tab2 = ttk.Frame(nb); nb.add(tab2, text="  ⚙️  Configurações  ")
        tab3 = ttk.Frame(nb); nb.add(tab3, text="  👁️  Pré-visualização  ")

        self._build_files_tab(tab1)
        self._build_config_tab(tab2)
        self._build_preview_tab(tab3)

        # Status bar
        self.status = tk.StringVar(value="Pronto. Selecione um arquivo CSV para começar.")
        tk.Label(self, textvariable=self.status,
                 bg="#0f3460", fg="#00d4ff",
                 font=("Segoe UI", 9), anchor="w", padx=8).pack(fill="x", side="bottom")

    def _row(self, parent, label, var, browse_cmd=None, row=0):
        tk.Label(parent, text=label, bg="#16213e", fg="#aaaadd",
                 font=("Segoe UI", 9)).grid(row=row, column=0, sticky="w", padx=8, pady=4)
        e = ttk.Entry(parent, textvariable=var, width=60)
        e.grid(row=row, column=1, sticky="ew", padx=4, pady=4)
        if browse_cmd:
            ttk.Button(parent, text="…", width=3, command=browse_cmd).grid(row=row, column=2, padx=4)
        return e

    def _build_files_tab(self, parent):
        parent.configure(style="TFrame")
        frm = ttk.LabelFrame(parent, text=" Seleção de Arquivos ", padding=12)
        frm.pack(fill="x", padx=16, pady=12)
        frm.columnconfigure(1, weight=1)

        self._row(frm, "Arquivo CSV de entrada:", self.csv_path, self._browse_csv, row=0)
        self._row(frm, "Arquivo EDI de saída:",   self.edi_path, self._browse_edi, row=1)

        btn_frm = tk.Frame(parent, bg="#1a1a2e")
        btn_frm.pack(pady=12)

        tk.Button(btn_frm, text="🔍  Carregar CSV",  command=self._load_csv,
                  bg="#0f3460", fg="#00d4ff", font=("Segoe UI", 11, "bold"),
                  relief="flat", padx=20, pady=8, cursor="hand2").pack(side="left", padx=8)

        tk.Button(btn_frm, text="⚡  Converter para EDI", command=self._convert,
                  bg="#e94560", fg="white", font=("Segoe UI", 11, "bold"),
                  relief="flat", padx=20, pady=8, cursor="hand2").pack(side="left", padx=8)

        # Tabela de prévia CSV
        tbl_frm = ttk.LabelFrame(parent, text=" Dados CSV Carregados ", padding=8)
        tbl_frm.pack(fill="both", expand=True, padx=16, pady=4)

        self.tree = ttk.Treeview(tbl_frm, show="headings", height=10)
        vsb = ttk.Scrollbar(tbl_frm, orient="vertical",   command=self.tree.yview)
        hsb = ttk.Scrollbar(tbl_frm, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        style = ttk.Style()
        style.configure("Treeview", background="#0f3460", foreground="#e0e0ff",
                         fieldbackground="#0f3460", rowheight=22)
        style.configure("Treeview.Heading", background="#16213e", foreground="#00d4ff",
                         font=("Segoe UI", 9, "bold"))

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tbl_frm.rowconfigure(0, weight=1)
        tbl_frm.columnconfigure(0, weight=1)

    def _build_config_tab(self, parent):
        parent.configure(style="TFrame")

        frm1 = ttk.LabelFrame(parent, text=" Formato EDI ", padding=12)
        frm1.pack(fill="x", padx=16, pady=8)
        frm1.columnconfigure(1, weight=1)

        tk.Label(frm1, text="Tipo de formato:", bg="#16213e", fg="#aaaadd",
                 font=("Segoe UI", 9)).grid(row=0, column=0, sticky="w", padx=8, pady=4)
        cb = ttk.Combobox(frm1, textvariable=self.fmt_var,
                          values=list(FORMATS.keys()), state="readonly", width=30)
        cb.grid(row=0, column=1, sticky="w", padx=4, pady=4)
        cb.bind("<<ComboboxSelected>>", self._on_fmt_change)

        frm2 = ttk.LabelFrame(parent, text=" Separadores ", padding=12)
        frm2.pack(fill="x", padx=16, pady=8)
        frm2.columnconfigure(1, weight=1)

        for i, (lbl, var, hint) in enumerate([
            ("Separador de elementos:", self.sep_var,  "Ex: * (X12)  |  + (EDIFACT)  |  | (Custom)"),
            ("Terminador de segmento:", self.term_var, "Ex: ~ (X12)  |  ' (EDIFACT)  |  \\n (Custom)"),
            ("Sub-elemento:",           self.sub_var,  "Ex: > (X12)  |  : (EDIFACT)"),
        ]):
            tk.Label(frm2, text=lbl, bg="#16213e", fg="#aaaadd",
                     font=("Segoe UI", 9)).grid(row=i, column=0, sticky="w", padx=8, pady=3)
            ttk.Entry(frm2, textvariable=var, width=6).grid(row=i, column=1, sticky="w", padx=4, pady=3)
            tk.Label(frm2, text=hint, bg="#16213e", fg="#555577",
                     font=("Segoe UI", 8)).grid(row=i, column=2, sticky="w", padx=8)

        frm3 = ttk.LabelFrame(parent, text=" Identificadores ", padding=12)
        frm3.pack(fill="x", padx=16, pady=8)
        frm3.columnconfigure(1, weight=1)

        for i, (lbl, var) in enumerate([
            ("ID do Remetente:",   self.sender_var),
            ("ID do Destinatário:", self.receiver_var),
            ("Tipo de documento:", self.doctype_var),
            ("Número de controle:", self.ctrl_var),
        ]):
            tk.Label(frm3, text=lbl, bg="#16213e", fg="#aaaadd",
                     font=("Segoe UI", 9)).grid(row=i, column=0, sticky="w", padx=8, pady=3)
            ttk.Entry(frm3, textvariable=var, width=30).grid(row=i, column=1, sticky="w", padx=4, pady=3)

        # Botão salvar config
        tk.Button(parent, text="💾  Salvar configuração como JSON",
                  command=self._save_config,
                  bg="#16213e", fg="#00d4ff", font=("Segoe UI", 10),
                  relief="flat", padx=14, pady=6, cursor="hand2").pack(pady=8)

        tk.Button(parent, text="📂  Carregar configuração JSON",
                  command=self._load_config,
                  bg="#16213e", fg="#00d4ff", font=("Segoe UI", 10),
                  relief="flat", padx=14, pady=6, cursor="hand2").pack(pady=2)

    def _build_preview_tab(self, parent):
        parent.configure(style="TFrame")
        tk.Label(parent, text="Prévia do EDI gerado:", bg="#1a1a2e", fg="#aaaadd",
                 font=("Segoe UI", 9)).pack(anchor="w", padx=16, pady=(8,2))

        self.preview_text = scrolledtext.ScrolledText(
            parent,
            bg="#050d1a", fg="#00ff88",
            insertbackground="#00d4ff",
            font=("Consolas", 10),
            relief="flat", padx=8, pady=8
        )
        self.preview_text.pack(fill="both", expand=True, padx=16, pady=(0,8))

        tk.Button(parent, text="📋  Copiar EDI",
                  command=lambda: self.clipboard_clear() or self.clipboard_append(self.preview_text.get("1.0","end")),
                  bg="#16213e", fg="#00d4ff", font=("Segoe UI", 10),
                  relief="flat", padx=14, pady=6, cursor="hand2").pack(pady=4)

    # ── Eventos ─────────────────────────────────────────────────────────────

    def _on_fmt_change(self, _=None):
        fmt = self.fmt_var.get()
        if fmt == "X12 (ANSI)":
            self.sep_var.set("*"); self.term_var.set("~"); self.sub_var.set(">")
        elif fmt == "EDIFACT":
            self.sep_var.set("+"); self.term_var.set("'"); self.sub_var.set(":")
        else:
            self.sep_var.set("|"); self.term_var.set("\\n"); self.sub_var.set(":")

    def _browse_csv(self):
        p = filedialog.askopenfilename(filetypes=[("CSV files","*.csv"),("All files","*.*")])
        if p:
            self.csv_path.set(p)
            base = Path(p).stem
            self.edi_path.set(str(Path(p).parent / f"{base}.edi"))

    def _browse_edi(self):
        p = filedialog.asksaveasfilename(defaultextension=".edi",
                                         filetypes=[("EDI files","*.edi"),("All files","*.*")])
        if p: self.edi_path.set(p)

    def _load_csv(self):
        path = self.csv_path.get().strip()
        if not path or not os.path.exists(path):
            messagebox.showerror("Erro", "Selecione um arquivo CSV válido.")
            return
        try:
            with open(path, newline="", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                self._headers = reader.fieldnames or []
                self._rows    = list(reader)

            # Atualiza treeview
            self.tree.delete(*self.tree.get_children())
            self.tree["columns"] = self._headers
            for h in self._headers:
                self.tree.heading(h, text=h)
                self.tree.column(h, width=120, minwidth=60)
            for row in self._rows[:200]:
                self.tree.insert("", "end", values=[row.get(h,"") for h in self._headers])

            self.status.set(f"✅  {len(self._rows)} linhas carregadas  |  {len(self._headers)} colunas  |  {path}")
        except Exception as e:
            messagebox.showerror("Erro ao ler CSV", str(e))

    def _get_config(self):
        sep  = self.term_var.get().replace("\\n", "\n")
        return {
            "element_separator":     self.sep_var.get(),
            "segment_terminator":    sep,
            "sub_element_separator": self.sub_var.get(),
            "sender_id":             self.sender_var.get(),
            "receiver_id":           self.receiver_var.get(),
            "document_type":         self.doctype_var.get(),
            "control_number":        self.ctrl_var.get(),
            "segment_prefix":        "SEG",
        }

    def _convert(self):
        if not self._rows:
            messagebox.showwarning("Aviso", "Carregue um CSV primeiro.")
            return

        out_path = self.edi_path.get().strip()
        if not out_path:
            messagebox.showwarning("Aviso", "Defina o arquivo de saída EDI.")
            return

        try:
            fn  = FORMATS[self.fmt_var.get()]
            cfg = self._get_config()
            edi = fn(self._rows, self._headers, cfg)

            with open(out_path, "w", encoding="utf-8") as f:
                f.write(edi)

            # Atualiza prévia
            self.preview_text.delete("1.0", "end")
            self.preview_text.insert("1.0", edi[:8000] + ("\n\n... (truncado na prévia)" if len(edi)>8000 else ""))

            self.status.set(f"✅  EDI gerado com sucesso → {out_path}  ({len(edi):,} caracteres)")
            messagebox.showinfo("Concluído", f"Arquivo EDI gerado com sucesso!\n\n{out_path}")
        except Exception as e:
            messagebox.showerror("Erro na conversão", str(e))

    def _save_config(self):
        p = filedialog.asksaveasfilename(defaultextension=".json",
                                          filetypes=[("JSON","*.json")])
        if not p: return
        cfg = self._get_config()
        cfg["format"] = self.fmt_var.get()
        with open(p,"w",encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        messagebox.showinfo("Salvo", f"Configuração salva em:\n{p}")

    def _load_config(self):
        p = filedialog.askopenfilename(filetypes=[("JSON","*.json")])
        if not p: return
        with open(p,"r",encoding="utf-8") as f:
            cfg = json.load(f)
        if "format" in cfg:        self.fmt_var.set(cfg["format"])
        if "element_separator" in cfg:     self.sep_var.set(cfg["element_separator"])
        if "segment_terminator" in cfg:    self.term_var.set(cfg["segment_terminator"].replace("\n","\\n"))
        if "sub_element_separator" in cfg: self.sub_var.set(cfg["sub_element_separator"])
        if "sender_id" in cfg:    self.sender_var.set(cfg["sender_id"])
        if "receiver_id" in cfg:  self.receiver_var.set(cfg["receiver_id"])
        if "document_type" in cfg: self.doctype_var.set(cfg["document_type"])
        if "control_number" in cfg: self.ctrl_var.set(cfg["control_number"])
        messagebox.showinfo("Carregado", "Configuração carregada com sucesso!")


if __name__ == "__main__":
    app = App()
    app.mainloop()
