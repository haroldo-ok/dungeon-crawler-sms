/* SMS Dungeon - the script interpreter (ROM bank 0).

   Events and NPC talk are both scripts: bytecode compiled from the action
   lists in tools/content.py (compile_acts in gen.py), opcodes OP_* in gen.h.
   Branches (IF, ASK) are absolute jumps inside ev_script.  The script data
   lives in bank 1 and its text in the text bank (message_id maps it in).  */
#include <SMSlib.h>
#include "engine.h"
#include "core.h"
#include "game.h"

#define AT(p) (ev_script + ((p)[0] | ((unsigned int)(p)[1] << 8)))

static void give(unsigned char *v, unsigned char n)
{
    *v = *v + n > 99 ? 99 : *v + n;
}

static unsigned char talked;         /* dialogue used the menu rows: redraw the HUD */

/* a line of dialogue: wait for button 1 (or 2) */
static void talk_say(unsigned char m)
{
    message_id(m);
    clear_menu();
    if (fld(F_W)) print(fx, fy, "1 NEXT");
    poll_presses();
    while (!(poll_presses() & (PORT_A_KEY_1 | PORT_A_KEY_2))) { SMS_waitForVBlank(); sfx_update(); }
    talked = 1;
}

static const char * const YES_NO[2] = { "YES", "NO" };

static unsigned char talk_ask(unsigned char m)
{
    unsigned char r;
    message_id(m);
    r = ui_menu((const char **)YES_NO, 2);
    talked = 1;
    return r == 0;
}

/* run the script at ev_script + code; ex, ey = the cell it belongs to
   (an event's cell, or where the NPC stands: TAKE removes what is there) */
void run_script(unsigned int code, unsigned char ex, unsigned char ey)
{
    const unsigned char *p = ev_script + code;
    unsigned char k, have, need_redraw = 0, need_inv = 0;
    talked = 0;
    for (;;) {
        switch (*p++) {
        case OP_MSG:
            last_msg = *p;
            message_id(*p++);
            break;
        case OP_ITEM:   give(&items[p[0]], p[1]); p += 2; need_inv = 1; break;
        case OP_KEYS:   give(&nkeys, *p++); need_inv = 1; break;
        case OP_GOLD:   gold += p[0] | ((unsigned int)p[1] << 8); p += 2; need_inv = 1; break;
        case OP_HEAL:   hp = maxhp; mp = maxmp; draw_status(); break;
        case OP_TELE:
            px = p[0]; py = p[1]; pf = p[2]; p += 3;
            mark_visited();
            need_redraw = 1;
            break;
        case OP_STAIRS:
            change_level(p[0], p[1], p[2], p[3]); p += 4;
            need_inv = need_redraw = 1;          /* level name on the top line     */
            break;
        case OP_TAKE:
            k = obj_at(ex, ey, 0);
            if (k != 0xFF) obj_type[k] = 0;
            need_redraw = 1;
            break;
        case OP_OPEN:   open_cell(p[0], p[1]); p += 2; need_redraw = 1; break;
        case OP_SOUND:
            k = *p++;
            if (k == 0) SFX_PICKUP(); else if (k == 1) SFX_DOOR(); else SFX_MAGIC();
            break;
        case OP_WIN:    won = 1; ending_pending = 1; break;
        /* ---- dialogue and quests */
        case OP_SAY:    last_msg = *p; talk_say(*p++); break;
        case OP_ASK:    p = talk_ask(p[0]) ? p + 3 : AT(p + 1); break;
        case OP_JMP:    p = AT(p); break;
        case OP_IFFLAG:
            p = (quest_flags[p[0] >> 3] & (1 << (p[0] & 7))) ? p + 3 : AT(p + 1);
            break;
        case OP_IFITEM:
            have = p[0] == 0xFE ? nkeys : items[p[0]];
            p = have >= p[1] ? p + 4 : AT(p + 2);
            break;
        case OP_IFGOLD:
            p = gold >= (p[0] | ((unsigned int)p[1] << 8)) ? p + 4 : AT(p + 2);
            break;
        case OP_SET:    quest_flags[*p >> 3] |= 1 << (*p & 7); p++; break;
        case OP_CLEAR:  quest_flags[*p >> 3] &= ~(1 << (*p & 7)); p++; break;
        case OP_PAY: {
            unsigned int c = p[0] | ((unsigned int)p[1] << 8);
            gold = gold > c ? gold - c : 0;
            p += 2; need_inv = 1;
            break;
        }
        case OP_TAKEITEM:
            if (p[0] == 0xFE) nkeys = nkeys > p[1] ? nkeys - p[1] : 0;
            else items[p[0]] = items[p[0]] > p[1] ? items[p[0]] - p[1] : 0;
            p += 2; need_inv = 1;
            break;
        case OP_SHOP:   shop(); talked = 1; break;
        default:        goto done;               /* OP_END */
        }
    }
done:
    if (talked) { draw_explore_hud(); poll_presses(); }
    else if (need_inv) draw_inventory();
    if (need_redraw) redraw();
}
