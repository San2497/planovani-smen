"""Tabulka s posuvníkem společná pro hlavní okno, formulář a historii."""

from tkinter import ttk


def vytvor_tabulku(rodic, vyska, nazvy=()):
    ram = ttk.Frame(rodic)
    ram.pack(fill="both", expand=True)
    tabulka = ttk.Treeview(ram, show="headings", height=vyska)
    posuvnik = ttk.Scrollbar(ram, command=tabulka.yview)
    tabulka.configure(yscrollcommand=posuvnik.set)
    posuvnik.pack(side="right", fill="y")
    tabulka.pack(fill="both", expand=True)
    nastav_sloupce(tabulka, nazvy)
    return tabulka


def nastav_sloupce(tabulka, nazvy):
    tabulka["columns"] = list(nazvy)
    for nazev in nazvy:
        tabulka.heading(nazev, text=nazev, anchor="w")
        tabulka.column(nazev, width=120)


def vyprazdni(tabulka):
    tabulka.delete(*tabulka.get_children())
