# uno_core.py
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import List, Optional
import random


class Color(Enum):
    RED="piros"; YELLOW="sarga"; GREEN="zold"; BLUE="kek"; WILD="szabad"


class Kind(Enum):
    NUMBER=auto(); SKIP=auto(); REVERSE=auto(); DRAW_TWO=auto(); WILD=auto(); WILD_DRAW_FOUR=auto()


@dataclass(frozen=True)
class Card:
    color: Color; kind: Kind; value: Optional[int]=None
    def is_wild(self): return self.kind in (Kind.WILD, Kind.WILD_DRAW_FOUR)
    def label(self):
        if self.kind==Kind.NUMBER: return str(self.value)
        return {Kind.SKIP:"S", Kind.REVERSE:"R", Kind.DRAW_TWO:"+2", Kind.WILD:"W", Kind.WILD_DRAW_FOUR:"+4"}[self.kind]

@dataclass
class RuleSet:
    starting_hand_count:int=7
    stacking:bool=True
    chain_draw_wild:bool=True
    draw_is_always_allowed:bool=True
    must_call_uno:bool=True
    draw_penalty_miss_uno:int=2

@dataclass
class Player:
    name:str; is_bot:bool=False; hand:List[Card]=field(default_factory=list); said_uno:bool=False; out_pending:bool=False

class Game:
    def __init__(self, names:List[str], bot_count:int, rules:RuleSet|None=None, rng:random.Random|None=None):
        self.rules=rules or RuleSet()
        self.players=[Player(n) for n in names]+[Player(f"Bot {i+1}", is_bot=True) for i in range(bot_count)]
        if not (2 <= len(self.players) <= 6): raise ValueError("2–6 játékos szükséges.")
        self.rng=rng or random.Random()
        self.direction=1; self.current_index=0
        self.discard=[]; self.draw=[]
        self.current_color=Color.RED
        self.pending_draw=0; self.pending_draw_color=None
        self.winner=None; self.can_end_turn=False
        deck=self._make_deck(); self.rng.shuffle(deck); self.draw=deck
        for p in self.players:
            p.hand=self._draw(self.rules.starting_hand_count); p.said_uno=False; p.out_pending=False
        first=self._draw(1)[0]
        if first.kind==Kind.WILD_DRAW_FOUR:
            self.draw.insert(0, first); first=self._draw(1)[0]
        self.discard.append(first)
        self.current_color=first.color if not first.is_wild() else Color.RED

    def _make_deck(self):
        d = []
        colors = [Color.RED, Color.YELLOW, Color.GREEN, Color.BLUE]
        for c in colors:
            d.append(Card(c, Kind.NUMBER, 0))
        for _ in range(2):
            for c in colors:
                for n in range(1, 10):
                    d.append(Card(c, Kind.NUMBER, n))
                d.append(Card(c, Kind.SKIP))
                d.append(Card(c, Kind.REVERSE))
                d.append(Card(c, Kind.DRAW_TWO))
        for _ in range(4):
            # d.append(Card(Color.WILD, Kind.WILD))
            # d.append(Card(Color.WILD, Kind.WILD_DRAW_FOUR))
            d.append(Card(Color.WILD, Kind.WILD))
            d.append(Card(Color.WILD, Kind.WILD_DRAW_FOUR))  # Always black

        return d

    def _reshuffle(self):
        if len(self.discard)<=1: return
        top=self.discard.pop(); rest=list(self.discard); self.discard=[top]
        self.rng.shuffle(rest); self.draw.extend(rest)

    def _draw(self,n:int):
        res=[]
        for _ in range(n):
            if not self.draw:
                self._reshuffle()
                if not self.draw: break
            res.append(self.draw.pop())
        return res

    def top(self): return self.discard[-1] if self.discard else None

    def can_play(self, card:Card)->bool:
        top=self.top()
        if top is None: return True
        if self.pending_draw>0:
            if card.is_wild():
                if card.kind==Kind.WILD_DRAW_FOUR: return self.rules.stacking and self.rules.chain_draw_wild
                return False
            if self.pending_draw_color and card.color==self.pending_draw_color and card.kind in (Kind.SKIP, Kind.REVERSE):
                return True
            if self.rules.stacking and card.kind==Kind.DRAW_TWO: return True
            return False
        if card.is_wild(): return True
        if card.color==self.current_color: return True
        if card.kind==top.kind and card.kind in (Kind.SKIP,Kind.REVERSE,Kind.DRAW_TWO): return True
        if card.kind==Kind.NUMBER and top.kind==Kind.NUMBER and card.value==top.value: return True
        return False

    def play(self, idx_in_hand:int, chosen_color=None):
        if self.winner is not None: return
        p=self.players[self.current_index]
        if idx_in_hand<0 or idx_in_hand>=len(p.hand): return
        card=p.hand[idx_in_hand]
        if not self.can_play(card): return
        p.hand.pop(idx_in_hand); self.discard.append(card)
        if len(p.hand)!=1: p.said_uno=False
        if card.is_wild():
            if chosen_color is None or chosen_color==Color.WILD: chosen_color=self._choose_color(p)
            self.current_color=chosen_color
        else:
            self.current_color=card.color
        self._resolve_after(card, reacting=self.pending_draw>0)
        self._update_out_pending(self.current_index)

    def draw_one(self):
        if self.winner is not None: return
        self.players[self.current_index].hand.extend(self._draw(1))
        self.can_end_turn=False
        self.end_turn()

    def end_turn(self):
        if self.winner is not None: return
        if self.pending_draw>0:
            self.players[self.current_index].hand.extend(self._draw(self.pending_draw))
            self.pending_draw=0; self.pending_draw_color=None
        self.can_end_turn=False
        self._move_next(skipped=False)

    def say_uno(self):
        p=self.players[self.current_index]
        if len(p.hand)==2: p.said_uno=True

    def _resolve_after(self, card:Card, reacting:bool):
        self._apply_action(card, reacting=reacting)
        if not (reacting and card.kind==Kind.REVERSE):
            self._move_next(skipped=(card.kind==Kind.SKIP))

    def _apply_action(self, card:Card, reacting:bool):
        if card.kind==Kind.REVERSE:
            if reacting:
                self.direction*=-1
                self.current_index=self._norm(self.current_index + self.direction)
            else:
                if len(self.players)==2: self._move_next(skipped=True)
                else: self.direction*=-1
        elif card.kind==Kind.SKIP:
            if reacting:
                self.pending_draw=0; self.pending_draw_color=None
        elif card.kind==Kind.DRAW_TWO:
            self.pending_draw+=2; self.pending_draw_color=self.current_color
        elif card.kind==Kind.WILD_DRAW_FOUR:
            self.pending_draw+=4; self.pending_draw_color=self.current_color

    def _choose_color(self, p):
        counts={Color.RED:0,Color.YELLOW:0,Color.GREEN:0,Color.BLUE:0}
        for c in p.hand:
            if c.color in counts: counts[c.color]+=1
        best=max(counts, key=lambda k: counts[k])
        if counts[best]==0: return self.current_color if self.current_color!=Color.WILD else Color.RED
        return best

    def _move_next(self, skipped:bool):
        prev=self.current_index
        step=2 if skipped else 1
        self.current_index=self._norm(self.current_index + step*self.direction)
        if self.rules.must_call_uno and 0<=prev<len(self.players):
            if len(self.players[prev].hand)==1 and not self.players[prev].said_uno:
                self.players[prev].hand.extend(self._draw(self.rules.draw_penalty_miss_uno))
        self.can_end_turn=False
        self._check_delayed_win()

    def _check_delayed_win(self):
        idx=self.current_index
        if self.players[idx].out_pending and not self.players[idx].hand:
            self.winner=idx

    def _update_out_pending(self, idx:int):
        self.players[idx].out_pending = (len(self.players[idx].hand)==0)

    def _norm(self,i:int)->int:
        n=len(self.players); return (i % n + n) % n

def bot_turn(game:Game):
    if game.winner is not None: return ""
    p=game.players[game.current_index]
    if not p.is_bot: return ""
    if game.pending_draw>0:
        if game.pending_draw_color:
            for i,c in enumerate(list(p.hand)):
                if c.kind in (Kind.SKIP,Kind.REVERSE) and (not c.is_wild()) and c.color==game.pending_draw_color and game.can_play(c):
                    game.play(i); return f"{p.name}: reagált {game.current_color.value} színű SKIP/REVERSE-szel"
        for i,c in enumerate(list(p.hand)):
            if c.kind==Kind.DRAW_TWO and game.can_play(c): game.play(i); return f"{p.name}: +2-t tett rá"
        for i,c in enumerate(list(p.hand)):
            if c.kind==Kind.WILD_DRAW_FOUR and game.can_play(c): game.play(i); return f"{p.name}: +4-et tett rá"
        game.end_turn(); return f"{p.name}: nem tudott reagálni, felvette a büntetést és passzolt"
    playable=[i for i,c in enumerate(p.hand) if game.can_play(c)]
    if playable:
    #     game.play(playable[0])
    #     return f"{p.name}: lerakott egy lapot → {p.hand[playable[0]].color.value} {p.hand[playable[0]].label()}"
        card = p.hand[playable[0]]
        game.play(playable[0])
        return f"{p.name}: lerakott egy lapot → {card.color.value} {card.label()}"

    game.draw_one()
    # playable=[i for i,c in enumerate(p.hand) if game.can_play(c)]
    # if playable:
    #     game.play(playable[-1])
    #     return f"{p.name}: húzás után lerakott"
    game.end_turn(); return f"{p.name}: húzott és passzolt"
