# SPDX-License-Identifier: LGPL-2.1-or-later
# Copyright (c) 2026 OficineRobotica
"""Tiny built-in translation layer (English source strings, Italian table)."""

import FreeCAD as App

_IT = {
    # generic
    "Plastic": "Plastic",
    "Plastic part design helpers": "Aiuti alla progettazione di parti in plastica",
    "Reference": "Riferimento",
    "Dimensions": "Dimensioni",
    "Positions": "Posizioni",
    "Material and process": "Materiale e processo",
    "Rule": "Regola",
    "Mechanical data": "Dati meccanici",
    "Auto proportions": "Proporzioni automatiche",
    "Pick positions": "Scegli posizioni",
    "Pick face": "Scegli faccia",
    "Stop picking": "Fine selezione",
    "Clear positions": "Azzera posizioni",
    "Click on the model to add positions": "Clicca sul modello per aggiungere posizioni",
    "Click a planar face of the model": "Clicca una faccia piana del modello",
    "Wall thickness": "Spessore parete",
    "Reference wall thickness used for automatic proportions":
        "Spessore parete di riferimento usato per le proporzioni automatiche",
    "Draft angle": "Angolo di sformo",
    "Reversed": "Inverti direzione",
    "Angle": "Angolo",
    "Width": "Larghezza",
    "Height": "Altezza",
    "Depth": "Profondità",
    "Clearance": "Gioco",
    "Thickness": "Spessore",
    "positions": "posizioni",
    "No active Body": "Nessun Body attivo",
    "Activate a Part Design Body (double-click it) or select a face or sketch belonging to one.":
        "Attiva un Body Part Design (doppio clic) oppure seleziona una faccia o uno schizzo che gli appartiene.",
    "The Body is empty: create the base shape first (pad, shell...).":
        "Il Body è vuoto: crea prima la forma di base (pad, guscio...).",
    # rule
    "Plastic rule": "Regola plastica",
    "Material, process and default proportions used by the Plastic tools":
        "Materiale, processo e proporzioni predefinite usate dagli strumenti Plastic",
    "Material": "Materiale",
    "Process": "Processo",
    "Injection molding": "Stampaggio a iniezione",
    "FDM 3D printing": "Stampa 3D FDM",
    "Resin / SLS printing": "Stampa resina / SLS",
    "Nominal wall": "Parete nominale",
    "Rib ratio": "Rapporto nervatura",
    "Rib root thickness as a fraction of the wall (0.5-0.6 avoids sink marks)":
        "Spessore alla base della nervatura come frazione della parete (0,5-0,6 evita i risucchi)",
    "Clearance between mating parts": "Gioco tra parti accoppiate",
    "Allowable strain": "Deformazione ammissibile",
    "Short-term allowable strain used to size snap-fits (indicative, check the datasheet)":
        "Deformazione ammissibile a breve termine per dimensionare gli incastri (indicativa, verifica la scheda tecnica)",
    "Elastic modulus": "Modulo elastico",
    "Friction coefficient": "Coefficiente d'attrito",
    # boss
    "Mounting boss": "Torretta di fissaggio",
    "Screw boss for self-tapping screws or heat-set inserts, with gussets and lead-in":
        "Torretta per viti autofilettanti o inserti a caldo, con nervature di rinforzo e invito",
    "Fastener": "Fissaggio",
    "Custom": "Personalizzato",
    "Screw": "Vite",
    "Insert": "Inserto",
    "Boss": "Torretta",
    "Hole": "Foro",
    "Gussets": "Nervature di rinforzo",
    "Boss height above the picked face (face mode)": "Altezza della torretta dalla faccia scelta (modalità faccia)",
    "Outer diameter": "Diametro esterno",
    "Outer diameter at the top of the boss": "Diametro esterno in cima alla torretta",
    "Hole diameter": "Diametro foro",
    "Hole depth": "Profondità foro",
    "Lead-in chamfer": "Smusso di invito",
    "Count": "Numero",
    "Number of gussets (0 = none)": "Numero di nervature di rinforzo (0 = nessuna)",
    "Gusset thickness": "Spessore nervatura",
    "Gusset length": "Lunghezza nervatura",
    "Radial length of the gusset at the wall": "Lunghezza radiale della nervatura sulla parete",
    "Top offset": "Distanza dalla cima",
    "Distance between the boss top and the gusset top": "Distanza tra la cima della torretta e la cima della nervatura",
    "Rotation": "Rotazione",
    "Max length": "Lunghezza massima",
    "Search distance for the wall in sketch mode (0 = automatic)":
        "Distanza di ricerca della parete in modalità schizzo (0 = automatica)",
    "Wall around hole": "Parete attorno al foro",
    "Boss wall / part wall": "Parete torretta / parete pezzo",
    "Hole depth / diameter": "Profondità / diametro foro",
    "Mode": "Modalità",
    "Sketch points": "Punti dello schizzo",
    "Face positions": "Posizioni su faccia",
    # snap
    "Snap hook": "Gancio a scatto",
    "Cantilever snap-fit hook sized from the wall thickness, with strain check":
        "Gancio a scatto a sbalzo dimensionato sullo spessore parete, con verifica della deformazione",
    "Beam": "Braccio",
    "Head": "Testa",
    "Beam length": "Lunghezza braccio",
    "Root thickness": "Spessore alla base",
    "Tip ratio": "Rapporto punta",
    "Tip thickness / root thickness (0.5 = tapered beam, lower strain)":
        "Spessore punta / spessore base (0,5 = braccio rastremato, meno deformazione)",
    "Undercut": "Sottosquadro",
    "Hook overhang = deflection needed during assembly":
        "Sporgenza del gancio = flessione necessaria durante il montaggio",
    "Insertion angle": "Angolo di inserimento",
    "Retention angle": "Angolo di ritenuta",
    "90 = permanent joint, lower values make it releasable":
        "90 = giunto permanente, valori minori lo rendono smontabile",
    "Head land": "Tratto piano testa",
    "Root radius": "Raggio alla base",
    "Strain": "Deformazione",
    "Deflection force": "Forza di flessione",
    "Mating force": "Forza di montaggio",
    "Max undercut": "Sottosquadro max",
    "Snap slot": "Asola per gancio",
    "Window / pocket that receives a snap hook, with clearance":
        "Finestra / tasca che riceve un gancio a scatto, con gioco",
    "Size from hook": "Dimensiona dal gancio",
    "Opening": "Apertura",
    # rib
    "Rib network": "Nervature",
    "Ribs and webs from a sketch or as a grid, extended to the walls with draft":
        "Nervature e griglie da schizzo o a griglia, estese fino alle pareti con sformo",
    "Pattern": "Schema",
    "Sketch": "Schizzo",
    "Lines": "Linee",
    "Grid": "Griglia",
    "Radial": "Radiale",
    "Rib": "Nervatura",
    "Thickness at the wall (root)": "Spessore sulla parete (base)",
    "Extend to walls": "Estendi alle pareti",
    "Extend the free ends of the ribs until they meet the walls":
        "Estende le estremità libere delle nervature fino a incontrare le pareti",
    "Spacing X": "Passo X",
    "Spacing Y": "Passo Y",
    "Spokes": "Raggi",
    "Rib height above the picked face (pattern modes)": "Altezza delle nervature dalla faccia scelta (schemi)",
    "Root / wall": "Base / parete",
    "Tip thickness": "Spessore in punta",
    "Rib height": "Altezza nervatura",
    "Height / thickness": "Altezza / spessore",
    # lip
    "Lip": "Labbro",
    "Groove": "Scanalatura",
    "Lip along the parting edge of a half shell (male side)":
        "Labbro lungo il bordo di chiusura di un semiguscio (lato maschio)",
    "Groove along the parting edge of a half shell (female side), with clearance":
        "Scanalatura lungo il bordo di chiusura di un semiguscio (lato femmina), con gioco",
    "Reference edge": "Bordo di riferimento",
    "Outer": "Esterno",
    "Inner": "Interno",
    "Offset": "Distanza dal bordo",
    "Distance of the lip from the reference edge": "Distanza del labbro dal bordo di riferimento",
    "Chamfer": "Smusso",
    "Lead-in chamfer on the lip top": "Smusso di invito in cima al labbro",
    "Keep inside wall": "Limita alla parete",
    "Trim the lip so it never overhangs the rim face": "Taglia il labbro perché non sporga dalla faccia del bordo",
    "Outer wall left": "Parete esterna residua",
    "Inner wall left": "Parete interna residua",
    "Groove width": "Larghezza scanalatura",
    "Groove depth": "Profondità scanalatura",
    "Rim width": "Larghezza bordo",
}

_lang = None


def _language():
    global _lang
    if _lang is None:
        try:
            _lang = App.ParamGet("User parameter:BaseApp/Preferences/General").GetString("Language", "English")
        except Exception:
            _lang = "English"
    return _lang


def tr(text):
    if _language().startswith("Ital"):
        return _IT.get(text, text)
    return text
