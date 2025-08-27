# main.py – PyGame GUI with next-indicator and log
import pygame, sys
from uno_core import Game, RuleSet, Color, bot_turn, Kind

WIDTH, HEIGHT = 1200, 720
CARD_W, CARD_H = 90, 130
MARGIN = 12
FPS = 60

COLOR_MAP = {
    Color.RED: (220,60,60),
    Color.YELLOW: (230,200,40),
    Color.GREEN: (60,180,90),
    Color.BLUE: (60,120,220),
    Color.WILD: (0,0,0),
}


def draw_card(surface, x, y, card, enforced_color=None, selected=False):
    base = Color.WILD if card.kind in [Kind.WILD, Kind.WILD_DRAW_FOUR] else (enforced_color if (card.is_wild() and enforced_color) else (card.color if not card.is_wild() else Color.WILD))
    col = COLOR_MAP[base]
    rect = pygame.Rect(x, y, CARD_W, CARD_H)
    pygame.draw.rect(surface, col, rect, border_radius=14)
    pygame.draw.rect(surface, (240,240,240), rect, width=3, border_radius=14)
    font = pygame.font.SysFont("arialrounded", 36, bold=True)
    label = card.label()
    text = font.render(label, True, (255,255,255))
    surface.blit(text, (x + CARD_W//2 - text.get_width()//2, y + CARD_H//2 - text.get_height()//2))
    if selected:
        pygame.draw.rect(surface, (255,255,255), rect, width=6, border_radius=14)

    # Draw label below the card
    small_font = pygame.font.SysFont("arial", 16)
    label_text = small_font.render(label, True, (255, 255, 255))
    surface.blit(label_text, (x + CARD_W // 2 - label_text.get_width() // 2, y + CARD_H + 4))


def draw_button(surface, rect, text, active=True):
    col = (40,140,255) if active else (120,120,120)
    pygame.draw.rect(surface, col, rect, border_radius=10)
    pygame.draw.rect(surface, (20,20,20), rect, width=2, border_radius=10)
    font = pygame.font.SysFont("arial", 20, bold=True)
    t = font.render(text, True, (255,255,255))
    surface.blit(t, (rect.centerx - t.get_width()//2, rect.centery - t.get_height()//2))

def color_picker(surface):
    choices = [Color.RED, Color.YELLOW, Color.GREEN, Color.BLUE]
    rects = []
    w = 80; h = 80
    cx = WIDTH//2 - (w*2 + 30)//2; cy = HEIGHT//2 - h//2
    s = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA); s.fill((0,0,0,160)); surface.blit(s, (0,0))
    for i,c in enumerate(choices):
        r = pygame.Rect(cx + i*(w+10), cy, w, h)
        pygame.draw.rect(surface, COLOR_MAP[c], r, border_radius=12)
        rects.append((r,c))
    pygame.display.flip()
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT: pygame.quit(); sys.exit(0)
            if event.type == pygame.MOUSEBUTTONDOWN and event.button==1:
                mx,my = event.pos
                for r,c in rects:
                    if r.collidepoint(mx,my):
                        return c

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("UNO+ (HU) – PyGame")
    clock = pygame.time.Clock()
    big = pygame.font.SysFont("arial", 28, bold=True)
    small = pygame.font.SysFont("arial", 16)

    names = ["Te"]; bot_count = 2
    game = Game(names, bot_count, rules=RuleSet())

    selected_index = None
    bot_timer = 0
    BOT_DELAY = 1000
    game_log = []  # last events

    btn_draw = pygame.Rect(WIDTH-320, HEIGHT-70, 90, 40)
    btn_pass = pygame.Rect(WIDTH-220, HEIGHT-70, 90, 40)
    btn_uno  = pygame.Rect(WIDTH-120, HEIGHT-70, 90, 40)

    while True:
        dt = clock.tick(FPS)
        screen.fill(COLOR_MAP.get(game.current_color, (25, 30, 40)))
        top = game.top()
        info = f"Irány: {'<-' if game.direction==1 else '->'} | Szín: {game.current_color.value} | Felhalmozott: +{game.pending_draw}"
        screen.blit(big.render(info, True, (240,240,240)), (MARGIN, MARGIN))

        # Next player indicator
        next_idx = (game.current_index + game.direction) % len(game.players)
        nxt = game.players[next_idx].name
        next_text = big.render(f"Következő: {nxt}", True, (200,220,255))
        screen.blit(next_text, (MARGIN, MARGIN + 32))

        # Log panel
        panel_x = WIDTH - 360
        pygame.draw.rect(screen, (35,45,60), (panel_x, 20, 340, 260), border_radius=12)
        pygame.draw.rect(screen, (80,100,140), (panel_x, 20, 340, 260), width=2, border_radius=12)
        screen.blit(small.render("Utolsó lépések:", True, (230,230,230)), (panel_x + 10, 28))
        for i, msg in enumerate(game_log[-8:]):
            screen.blit(small.render(f"• {msg}", True, (220,220,220)), (panel_x + 10, 50 + i*22))

        # piles
        cx, cy = WIDTH//2 - CARD_W//2, HEIGHT//2 - CARD_H//2 - 40
        pygame.draw.rect(screen, (30,30,30), (cx-140, cy, CARD_W, CARD_H), border_radius=14)
        screen.blit(small.render(f"Húzó ({len(game.draw)})", True, (220,220,220)), (cx-140, cy - 20))
        screen.blit(small.render("Lerakó", True, (220,220,220)), (cx, cy - 20))
        if top:
            from uno_core import Color as C
            draw_card(screen, cx, cy, top, enforced_color=game.current_color)

        # players list
        y = 80
        for i,p in enumerate(game.players):
            mark = " ←" if i==game.current_index else ""
            txt = f"{p.name}: {len(p.hand)} lap" + ("*" if p.out_pending else "") + mark
            screen.blit(small.render(txt, True, (230,230,230)), (MARGIN, y)); y += 20

        # human hand
        human = game.players[0]
        card_x = MARGIN; base_y = HEIGHT - CARD_H - 100
        card_rects = []
        for i,card in enumerate(human.hand):
            r = pygame.Rect(card_x, base_y, CARD_W, CARD_H)
            card_rects.append(r)
            draw_card(screen, r.x, r.y, card, enforced_color=game.current_color)
            card_x += CARD_W + 10

        draw_button(screen, btn_draw, "Húzás", True)
        draw_button(screen, btn_pass, "Passz", game.can_end_turn or game.pending_draw>0)
        draw_button(screen, btn_uno,  "UNO!", len(human.hand)==2)

        if game.winner is not None:
            winner_name = game.players[game.winner].name
            msg = big.render(f"Nyertes: {winner_name}!", True, (255,215,80))
            screen.blit(msg, (WIDTH//2 - msg.get_width()//2, 20))

        for event in pygame.event.get():
            if event.type == pygame.QUIT: pygame.quit(); sys.exit(0)
            if event.type == pygame.MOUSEBUTTONDOWN and event.button==1:
                mx,my = event.pos
                for idx, r in enumerate(card_rects):
                    if r.collidepoint(mx,my) and game.winner is None and game.current_index==0:
                        card = human.hand[idx]
                        if game.can_play(card):
                            if card.is_wild():
                                chosen = color_picker(screen)
                                game.play(idx, chosen_color=chosen)
                                game_log.append(f"Te: WILD → {game.current_color.value}")
                            else:
                                game.play(idx)
                                # game_log.append("Te: leraktál egy lapot")
                                game_log.append(f"Te: leraktál egy lapot → {card.color.value} {card.label()}")
                        break
                if btn_draw.collidepoint(mx,my) and game.winner is None and game.current_index==0:
                    game.draw_one(); game_log.append("Te: húztál 1 lapot")
                if btn_pass.collidepoint(mx,my) and game.winner is None and game.current_index==0:
                    game.end_turn(); game_log.append("Te: passzoltál")
                if btn_uno.collidepoint(mx,my) and game.winner is None and game.current_index==0 and len(human.hand)==2:
                    game.say_uno(); game_log.append("Te: UNO!")

        if game.winner is None and game.current_index != 0:
            top = game.top()
            if top:
                draw_card(screen, WIDTH // 2 - CARD_W // 2, HEIGHT // 2 - CARD_H // 2 - 40, top,
                          enforced_color=game.current_color)
            pygame.display.flip()
            pygame.time.wait(BOT_DELAY)
            msg = bot_turn(game)
            if msg: game_log.append(msg)
        pygame.display.flip()

if __name__ == "__main__":
    main()
