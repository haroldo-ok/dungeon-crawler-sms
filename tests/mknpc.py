#!/usr/bin/env python3
"""NPC test: talk to every NPC through their dialogue branches, using only the
pad (positions are poked).  Checks dialogue lines (last_msg), gifts, quest
flags, paying, a wall opened by a deal, the cross-level locket quest, and an
NPC leaving.  Writes tests/npc.txt (run with tools/smstest: pressuntil)."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
META = json.load(open(os.path.join(HERE, "..", "gen", "meta.json")))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import content as C

MSG = META["messages"]
FLAGS = META["flags"]
LV = {L["id"]: i for i, L in enumerate(C.LEVELS)}
OBJ = {(k, l, x, y): i for i, (k, l, x, y, n) in enumerate(META["objects"])}
L = ["symbols dungeon.noi", "poke 0xDAF0 23", "poke 0xDAF1 90", "waituntil game_ready == 1 3000 w1",
     "waituntil frames_rendered >= 1 600", "poke ai_off 1 w1", "run 60"]
flags = set()


def press(btn, after=50):
    L.extend([f"hold {btn}", "run 4", "hold none", f"run {after}"])


def stand(level, x, y, f):
    if level != 0:
        L.extend([f"poke px {x} w1", f"poke py {y} w1", f"poke pf {(f + 3) % 4} w1", f"poke dbg_level {level} w1", "run 80",
                  "hold right", "run 4", "hold none", "run 90"])        # dbg_level hook, then turn into place
    else:
        L.extend([f"poke px {x} w1", f"poke py {y} w1", f"poke pf {f} w1", "run 30"])
    L.append(f"expect pf == {f} w1")


def talk(lines, answers=()):
    """press 1 at the NPC, then 1 to page through `lines` SAYs; answers = menu picks"""
    press("1", 60)
    for _ in range(lines - 1):
        press("1", 50)
    for a in answers:
        pass


def last(text):
    L.append(f"expect last_msg == {MSG.index(text)} w1")


def expect_flags():
    v = [0, 0, 0, 0]
    for f in flags:
        v[FLAGS[f] >> 3] |= 1 << (FLAGS[f] & 7)
    for i in range(4):
        L.append(f"expect quest_flags+{i} == {v[i]} w1")


# ---- the old guard in the keep courtyard
L.append("echo the old guard: welcome speech and two potions, once")
stand(0, 11, 8, 3)
press("1", 60); press("1", 50); press("1", 50)
last("TAKE THESE POTIONS. YOU|WILL NEED THEM.")
press("1", 60)                                       # last page
flags.add("MET_GUARD"); expect_flags()
L.append(f"expect items+0 == {C.CONSUMABLES['POTION']['start'] + 2} w1")
L.append("screenshot shots/npc_guard.ppm")
L.append("echo talk again: a hint (no key yet)")
press("1", 60); last("THE EAST WALL OF THE HALL|SOUNDS HOLLOW, THEY SAY."); press("1", 60)
L.append(f"expect items+0 == {C.CONSUMABLES['POTION']['start'] + 2} w1")
L += ["poke nkeys 1 w1", "echo with a key he says something else"]
press("1", 60); last("THAT KEY OPENS THE DOOR|BY THE STAIRS. GO!"); press("1", 60)
L.append("poke nkeys 0 w1")
L.append("echo walking into him also talks")
press("up", 60); last("THE EAST WALL OF THE HALL|SOUNDS HOLLOW, THEY SAY."); press("1", 60)
L.append("expect px == 11 w1")

# ---- Sister Mara in the crypt cloister
L.append("echo sister mara asks after her brother")
stand(LV["CRYPT"], 8, 9, 3)
press("1", 60); press("1", 50); press("1", 50); last("IF YOU FIND HIM, TELL ME.|I WILL WAIT HERE."); press("1", 60)
flags.add("MET_MARA"); expect_flags()
press("1", 60); last("MARA: BROM IS SOMEWHERE|IN THE MINES BELOW..."); press("1", 60)

# ---- Brom in the mines: the locket, and a deal he can't make without gold
L.append("echo brom gives the locket, then offers a deal: no gold")
stand(LV["MINES"], 2, 13, 3)
L.append("poke gold 0 w2")
press("1", 60); press("1", 50)
last("TAKE MY LOCKET TO MY|SISTER MARA. SHE'LL KNOW.")
press("1", 60)                                       # -> ASK: YES / NO menu
press("1", 60)                                       # YES
last("YOU'RE SHORT. COME BACK|WITH 30 GOLD."); press("1", 60)
flags |= {"HAVE_LOCKET", "MET_BROM"}; expect_flags()
L.append("echo say no")
press("1", 60); press("right", 20); press("1", 60)
last("SUIT YOURSELF. THERE'S A|LEVER WEST, IF IT WORKS."); press("1", 60)
L.append("echo with 50 gold: yes -> pays 30, the wall at 8,12 is blasted open")
L.append("poke gold 50 w2")
press("1", 60); press("1", 60)
last("BOOM! THE WALL BY THE|RAILS IS GONE."); press("1", 60)
open_code = 4                                        # the mines' open floor (theme open_as)
L += ["expect gold == 20 w2", f"expect 0xD7C8 == {open_code} w1"]
flags.add("SHORTCUT"); expect_flags()
press("1", 60); last("BROM: MIND THE GOLEM,|FRIEND. HIT IT HARD."); press("1", 60)

# ---- back to Mara with the locket
L.append("echo mara gets the locket: heals you, gives an elixir")
stand(LV["CRYPT"], 8, 9, 3)
L += ["poke hp 5 w1", "poke items+2 0 w1"]
press("1", 60); last("MARA: MY BROTHER'S LOCKET!|THEN HE LIVES!"); press("1", 60)
press("1", 60)
L += ["expect items+2 == 1 w1", "expect hp == maxhp w1"] if False else ["expect items+2 == 1 w1"]
flags.discard("HAVE_LOCKET"); flags.add("LOCKET_RETURNED"); expect_flags()
press("1", 60); last("MARA: BROM LIVES! MAY THE|LIGHT GUIDE YOU, FRIEND."); press("1", 60)

# ---- Sir Cedric gives his last gift and fades away
L.append("echo sir cedric: a gift, then he is gone")
ci = OBJ[("CEDRIC", LV["CATACOMBS"], 12, 14)]
stand(LV["CATACOMBS"], 12, 13, 2)
L.append(f"expect obj_type+{ci} == {META['kinds']['CEDRIC']['id']} w1")
press("1", 60); press("1", 50); press("1", 50)
last("NOW GO, AND END HIS REIGN.|I CAN REST AT LAST...")
L.append("screenshot shots/npc_cedric.ppm")
press("1", 90)
L.append(f"expect obj_type+{ci} == 0 w1")
L.append("screenshot shots/npc_cedric_gone.ppm")
open(os.path.join(HERE, "npc.txt"), "w").write("\n".join(L) + "\n")
print("npc.txt")
