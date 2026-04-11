#!/usr/bin/env python3
"""A classic platformer game built with Pygame."""

import pygame
import sys
import random
import math

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600
FPS = 60
TILE_SIZE = 40

# Physics
GRAVITY = 0.8
MAX_FALL_SPEED = 15
PLAYER_SPEED = 5
PLAYER_JUMP_FORCE = -14
COYOTE_TIME = 6  # frames of grace after leaving a platform
JUMP_BUFFER = 8  # frames of buffered jump input

# Colours
SKY_TOP = (135, 206, 235)
SKY_BOTTOM = (200, 230, 255)
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
RED = (220, 50, 50)
YELLOW = (255, 215, 0)
GREEN = (34, 139, 34)
DARK_GREEN = (0, 100, 0)
BROWN = (139, 90, 43)
DARK_BROWN = (100, 60, 20)
GREY = (130, 130, 130)
DARK_GREY = (80, 80, 80)
BLUE = (65, 105, 225)
ORANGE = (255, 140, 0)
PURPLE = (148, 103, 189)
LIGHT_BLUE = (173, 216, 230)

# ---------------------------------------------------------------------------
# Helper: draw gradient background
# ---------------------------------------------------------------------------
def draw_gradient(surface, top_color, bottom_color):
    h = surface.get_height()
    for y in range(h):
        ratio = y / h
        r = int(top_color[0] * (1 - ratio) + bottom_color[0] * ratio)
        g = int(top_color[1] * (1 - ratio) + bottom_color[1] * ratio)
        b = int(top_color[2] * (1 - ratio) + bottom_color[2] * ratio)
        pygame.draw.line(surface, (r, g, b), (0, y), (surface.get_width(), y))


# Cache the gradient so we don't redraw every frame
_gradient_cache = None

def get_gradient(width, height):
    global _gradient_cache
    if _gradient_cache is None or _gradient_cache.get_size() != (width, height):
        _gradient_cache = pygame.Surface((width, height))
        draw_gradient(_gradient_cache, SKY_TOP, SKY_BOTTOM)
    return _gradient_cache


# ---------------------------------------------------------------------------
# Particle system (for jump dust, coin sparkle, death effect)
# ---------------------------------------------------------------------------
class Particle:
    def __init__(self, x, y, vx, vy, color, life, size=3, gravity=0.1):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.color = color
        self.life = life
        self.max_life = life
        self.size = size
        self.gravity = gravity

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += self.gravity
        self.life -= 1

    def draw(self, surface, camera_x, camera_y):
        alpha = self.life / self.max_life
        r = min(255, int(self.color[0] * alpha + 255 * (1 - alpha)))
        g = min(255, int(self.color[1] * alpha + 255 * (1 - alpha)))
        b = min(255, int(self.color[2] * alpha + 255 * (1 - alpha)))
        size = max(1, int(self.size * alpha))
        pygame.draw.circle(surface, (r, g, b),
                           (int(self.x - camera_x), int(self.y - camera_y)), size)


class ParticleSystem:
    def __init__(self):
        self.particles = []

    def emit(self, x, y, count, color, speed=2, life=20, size=3, gravity=0.1):
        for _ in range(count):
            angle = random.uniform(0, 2 * math.pi)
            spd = random.uniform(0.5, speed)
            vx = math.cos(angle) * spd
            vy = math.sin(angle) * spd - 1
            self.particles.append(
                Particle(x, y, vx, vy, color,
                         random.randint(life // 2, life), size, gravity))

    def emit_jump_dust(self, x, y):
        for _ in range(6):
            vx = random.uniform(-1.5, 1.5)
            vy = random.uniform(-0.5, 0.5)
            self.particles.append(
                Particle(x, y, vx, vy, BROWN, random.randint(8, 15), 2, 0.05))

    def update(self):
        self.particles = [p for p in self.particles if p.life > 0]
        for p in self.particles:
            p.update()

    def draw(self, surface, camera_x, camera_y):
        for p in self.particles:
            p.draw(surface, camera_x, camera_y)


# ---------------------------------------------------------------------------
# Animated coin
# ---------------------------------------------------------------------------
class Coin:
    def __init__(self, x, y):
        self.rect = pygame.Rect(x + 8, y + 8, 24, 24)
        self.x = x
        self.y = y
        self.collected = False
        self.bob_offset = random.uniform(0, 2 * math.pi)

    def update(self, frame):
        self.bob_y = math.sin(frame * 0.05 + self.bob_offset) * 4

    def draw(self, surface, camera_x, camera_y, frame):
        if self.collected:
            return
        # Bobbing coin with a simple squash/stretch
        scale = abs(math.sin(frame * 0.04 + self.bob_offset))
        w = max(4, int(20 * scale))
        cx = self.x + 20 - camera_x
        cy = self.y + 12 + self.bob_y - camera_y
        pygame.draw.ellipse(surface, YELLOW,
                            (cx - w // 2, cy, w, 20))
        pygame.draw.ellipse(surface, ORANGE,
                            (cx - w // 2 + 2, cy + 2, max(1, w - 4), 16))


# ---------------------------------------------------------------------------
# Enemy (patrolling)
# ---------------------------------------------------------------------------
class Enemy:
    def __init__(self, x, y, patrol_range=120):
        self.rect = pygame.Rect(x, y, 32, 32)
        self.start_x = x
        self.patrol_range = patrol_range
        self.speed = 1.5
        self.direction = 1
        self.alive = True
        self.frame = 0

    def update(self):
        if not self.alive:
            return
        self.frame += 1
        self.rect.x += self.speed * self.direction
        if self.rect.x > self.start_x + self.patrol_range:
            self.direction = -1
        elif self.rect.x < self.start_x:
            self.direction = 1

    def draw(self, surface, camera_x, camera_y):
        if not self.alive:
            return
        x = self.rect.x - camera_x
        y = self.rect.y - camera_y
        # Body
        pygame.draw.rect(surface, RED, (x, y + 4, 32, 28), border_radius=6)
        pygame.draw.rect(surface, (180, 30, 30), (x + 2, y + 6, 28, 24), border_radius=4)
        # Eyes
        eye_offset = 4 * self.direction
        pygame.draw.circle(surface, WHITE, (x + 10 + eye_offset, y + 14), 5)
        pygame.draw.circle(surface, WHITE, (x + 22 + eye_offset, y + 14), 5)
        pygame.draw.circle(surface, BLACK, (x + 11 + eye_offset, y + 15), 2)
        pygame.draw.circle(surface, BLACK, (x + 23 + eye_offset, y + 15), 2)
        # Feet animation
        foot_offset = math.sin(self.frame * 0.15) * 3
        pygame.draw.ellipse(surface, DARK_BROWN,
                            (x + 2, y + 28 + foot_offset, 10, 6))
        pygame.draw.ellipse(surface, DARK_BROWN,
                            (x + 20, y + 28 - foot_offset, 10, 6))


# ---------------------------------------------------------------------------
# Moving platform
# ---------------------------------------------------------------------------
class MovingPlatform:
    def __init__(self, x, y, width, move_range, axis="x", speed=1):
        self.rect = pygame.Rect(x, y, width, 16)
        self.start_x = x
        self.start_y = y
        self.move_range = move_range
        self.axis = axis
        self.speed = speed
        self.direction = 1
        self.dx = 0
        self.dy = 0

    def update(self):
        old_x = self.rect.x
        old_y = self.rect.y
        if self.axis == "x":
            self.rect.x += self.speed * self.direction
            if self.rect.x > self.start_x + self.move_range:
                self.direction = -1
            elif self.rect.x < self.start_x:
                self.direction = 1
        else:
            self.rect.y += self.speed * self.direction
            if self.rect.y > self.start_y + self.move_range:
                self.direction = -1
            elif self.rect.y < self.start_y:
                self.direction = 1
        self.dx = self.rect.x - old_x
        self.dy = self.rect.y - old_y

    def draw(self, surface, camera_x, camera_y):
        x = self.rect.x - camera_x
        y = self.rect.y - camera_y
        pygame.draw.rect(surface, GREY, (x, y, self.rect.width, self.rect.height),
                         border_radius=4)
        pygame.draw.rect(surface, DARK_GREY, (x + 2, y + 2, self.rect.width - 4, 4),
                         border_radius=2)


# ---------------------------------------------------------------------------
# Flag (goal)
# ---------------------------------------------------------------------------
class Flag:
    def __init__(self, x, y):
        self.rect = pygame.Rect(x, y - 60, 40, 100)
        self.x = x
        self.y = y

    def draw(self, surface, camera_x, camera_y, frame):
        bx = self.x - camera_x
        by = self.y - camera_y
        # Pole
        pygame.draw.rect(surface, DARK_GREY, (bx + 4, by - 60, 6, 100))
        pygame.draw.circle(surface, YELLOW, (bx + 7, by - 62), 5)
        # Flag waving
        wave = math.sin(frame * 0.08) * 3
        points = [
            (bx + 10, by - 55),
            (bx + 40 + wave, by - 48 + wave),
            (bx + 38 + wave * 0.5, by - 32 + wave * 0.5),
            (bx + 10, by - 30),
        ]
        pygame.draw.polygon(surface, RED, points)
        pygame.draw.polygon(surface, (180, 30, 30), points, 2)


# ---------------------------------------------------------------------------
# Levels — each level is a dict with tiles, coins, enemies, platforms, flag
# ---------------------------------------------------------------------------
def build_level(level_num):
    """Return (tiles, coins, enemies, moving_platforms, flag, player_start, level_width)."""

    layouts = {
        # Level 1 — Gentle introduction: flat ground, few gaps, 1 enemy
        1: [
            "                                                            F   ",
            "                                                           ===  ",
            "                                                                ",
            "                                                     ====       ",
            "                                              ===               ",
            "                     C  C                                       ",
            "          C   ===  ======            ===  C                     ",
            "   P     ===              C   ===         ===                   ",
            "  ===          E        =====    E                              ",
            "======  ====  ======  ========  ====  ====  ====  ====  ========",
        ],
        # Level 2 — Learning to jump: wider gaps, a few more enemies
        2: [
            "                                                                       F   ",
            "                                                                      ===  ",
            "                                                       C                   ",
            "                                                      ===    ====          ",
            "                     C     C                                                ",
            "         C         =====  ====      C  E  C      ===                       ",
            "   P   =====  E          ====     ========== ===                            ",
            "  ===        ====                                                           ",
            "      E          E    C      E      E                 E                     ",
            "====  ====  ========  ==  ========  ====  ====  ====  ====  ====  ==========",
        ],
        # Level 3 — Vertical challenge: tall jumps, stacked platforms
        3: [
            "                                                                     F   ",
            "                                                                    ===  ",
            "                                                              ===        ",
            "                                                        ===              ",
            "                                               C  ===                    ",
            "              C          C          C     ===                             ",
            "   P     ===  ===   ===  ===   ===  ===                                  ",
            "  ===                                       E                            ",
            "      E          E          E          ====   ====                       ",
            "====  ====  ====  ====  ====  ====  ====  ====  ====  ====  =============",
        ],
        # Level 4 — Enemy gauntlet: lots of patrolling enemies on flat ground
        4: [
            "                                                                           F   ",
            "                                                                          ===  ",
            "                                                                               ",
            "                                    C                         C                 ",
            "           C        C         C   =====  C          C       ===                 ",
            "   P      ===      ===       === E     E ===       ===                          ",
            "  ===  E       E         E            E        E        E                       ",
            "                                                                                ",
            "     E     E      E     E      E     E     E      E     E      E                ",
            "====  ====  ====  ====  ====  ====  ====  ====  ====  ====  ====  ====  ========",
        ],
        # Level 5 — Floating islands: platforms with big gaps below
        5: [
            "                                                                              F   ",
            "                                                                             ===  ",
            "                                                                                  ",
            "                                                        C                         ",
            "         C                C                 C          ===       ===               ",
            "   P    ===     C        ===    C          ===   E                                 ",
            "  ===          ===  E          ===   E                                             ",
            "                                                                                  ",
            "                                                                                  ",
            "===                                                                          =====",
        ],
        # Level 6 — The descent: platforms going down then back up
        6: [
            "   P                                                                          F   ",
            "  ===                                                                        ===  ",
            "       ===  C                                                          ===        ",
            "              ===                                                 ===             ",
            "          E      ===  C                                     ===                   ",
            "                        ===                           ===                         ",
            "                    E      ===   C              ===                               ",
            "                                  ===     ===                                     ",
            "                              E      === E    E                                   ",
            "                                       ====  ====  ====  ====  ====  =============",
        ],
        # Level 7 — Moving platform focus: gaps bridged by moving platforms
        7: [
            "                                                                              F   ",
            "                                                                             ===  ",
            "                                                                                  ",
            "                                                        C                         ",
            "              C                  C            C        ===                         ",
            "   P         ===      C         ===          ===                                  ",
            "  ===    E          ====    E           E                    E                     ",
            "                                                                                  ",
            "     E                   E           E            E                               ",
            "====  ====         ====         ====         ====         ====         ====  ======",
        ],
        # Level 8 — Stairway to heaven: ascending staircase with enemies
        8: [
            "                                                                                  F   ",
            "                                                                                 ===  ",
            "                                                                           ===        ",
            "                                                                C    ===              ",
            "                                                          ===  ===                    ",
            "                                              C     ===                               ",
            "   P                               C    ===   ===                                     ",
            "  ===  C              C       ===  ===              E                                 ",
            "      ===   C   ===  ===  E                    ====                                   ",
            "====  === E === ===                                   ====  ====  ====  ==============",
        ],
        # Level 9 — Zigzag: back and forth platforming
        9: [
            "                                                                                       F   ",
            "                                                                                      ===  ",
            "                                                                                           ",
            "                                                                             C   ===       ",
            "         C                                                              ===                ",
            "   P    ===                    C       C           C          C     ===                     ",
            "  ===         ===  C     ===  ===     ===    ===  ===   ===  ===                            ",
            "          E        ===            E             E          E                                ",
            "     E                       E          E                        E        E                 ",
            "====  ====  ====  ====  ====  ====  ====  ====  ====  ====  ====  ====  ====  ====  ========",
        ],
        # Level 10 — The pit run: long stretches with pits and fast enemies
        10: [
            "                                                                                            F   ",
            "                                                                                           ===  ",
            "                                                                                                ",
            "                                                                              C                 ",
            "              C            C             C            C           C           ===                ",
            "   P         ===          ===           ===          ===         ===     ===                     ",
            "  ===    E          E           E             E           E                                     ",
            "                                                                                                ",
            "     E          E          E           E           E          E          E                      ",
            "====  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ==========",
        ],
        # Level 11 — Sky fortress: high platforms, long falls, tight jumps
        11: [
            "   P              C                   C                    C                               F   ",
            "  ===   ===      ===        ===      ===       ===        ===       ===       ===         ===  ",
            "            ===       ===        ===       ===       ===        ===       ===                  ",
            "        E         E          E          E         E          E          E                      ",
            "                                                                                               ",
            "                                                                                               ",
            "                                                                                               ",
            "                                                                                               ",
            "                                                                                               ",
            "                                                                                          =====",
        ],
        # Level 12 — Final gauntlet: everything combined, long and hard
        12: [
            "                                                                                                          F   ",
            "                                                                                                         ===  ",
            "                                                                                                              ",
            "                                                                                        C         ===        ",
            "              C                  C            C           C          C          C       ===                    ",
            "   P     C   ===   C     C      ===     C    ===    C    ===   C    ===   C    ===  E                          ",
            "  ===   === E    E ===  ===  E       E      E    E      E    E         E                    E                 ",
            "                                                                                                              ",
            "     E          E          E          E          E          E          E          E              E             ",
            "====  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ===  ==========",
        ],
    }

    layout = layouts.get(level_num, layouts[12])

    tiles = []
    coins = []
    enemies = []
    flag = None
    player_start = (100, 400)
    level_width = len(layout[0]) * TILE_SIZE

    for row_i, row in enumerate(layout):
        for col_i, ch in enumerate(row):
            x = col_i * TILE_SIZE
            y = row_i * TILE_SIZE
            if ch == "=":
                tiles.append(pygame.Rect(x, y, TILE_SIZE, TILE_SIZE))
            elif ch == "C":
                coins.append(Coin(x, y))
            elif ch == "E":
                enemies.append(Enemy(x, y + 8))
            elif ch == "P":
                player_start = (x, y)
            elif ch == "F":
                flag = Flag(x, y)

    # Moving platforms per level — more and faster as levels progress
    moving_platforms = []
    if level_num == 1:
        moving_platforms.append(MovingPlatform(600, 280, 80, 100, "x", 1))
    elif level_num == 2:
        moving_platforms.append(MovingPlatform(400, 240, 80, 80, "y", 1))
        moving_platforms.append(MovingPlatform(900, 200, 80, 120, "x", 1.5))
    elif level_num == 3:
        moving_platforms.append(MovingPlatform(500, 180, 80, 100, "y", 1.2))
        moving_platforms.append(MovingPlatform(900, 250, 80, 120, "x", 1.5))
    elif level_num == 4:
        moving_platforms.append(MovingPlatform(300, 200, 80, 80, "y", 1))
        moving_platforms.append(MovingPlatform(700, 180, 80, 100, "x", 1.5))
    elif level_num == 5:
        # Floating islands — moving platforms are essential for crossing
        moving_platforms.append(MovingPlatform(280, 300, 80, 140, "x", 1.2))
        moving_platforms.append(MovingPlatform(600, 260, 80, 120, "x", 1.3))
        moving_platforms.append(MovingPlatform(1000, 220, 70, 100, "y", 1))
    elif level_num == 6:
        moving_platforms.append(MovingPlatform(200, 200, 80, 100, "y", 1))
        moving_platforms.append(MovingPlatform(600, 300, 80, 80, "x", 1.5))
    elif level_num == 7:
        # Moving platform focus level — many platforms bridge gaps
        moving_platforms.append(MovingPlatform(240, 300, 80, 160, "x", 1.2))
        moving_platforms.append(MovingPlatform(520, 260, 80, 120, "x", 1.4))
        moving_platforms.append(MovingPlatform(800, 300, 80, 140, "x", 1.3))
        moving_platforms.append(MovingPlatform(1100, 240, 80, 100, "y", 1.5))
    elif level_num == 8:
        moving_platforms.append(MovingPlatform(400, 240, 70, 100, "y", 1.3))
        moving_platforms.append(MovingPlatform(700, 200, 70, 80, "y", 1.5))
    elif level_num == 9:
        moving_platforms.append(MovingPlatform(350, 240, 80, 100, "x", 1.5))
        moving_platforms.append(MovingPlatform(750, 200, 80, 120, "x", 1.5))
        moving_platforms.append(MovingPlatform(1100, 180, 70, 80, "y", 1.2))
    elif level_num == 10:
        # Fast moving platforms over pits
        moving_platforms.append(MovingPlatform(250, 280, 70, 80, "x", 2))
        moving_platforms.append(MovingPlatform(550, 280, 70, 80, "x", 2))
        moving_platforms.append(MovingPlatform(850, 260, 70, 80, "y", 1.5))
        moving_platforms.append(MovingPlatform(1150, 280, 70, 80, "x", 2))
    elif level_num == 11:
        # Sky fortress — vertical moving platforms to help reach high areas
        moving_platforms.append(MovingPlatform(300, 100, 60, 200, "y", 1.2))
        moving_platforms.append(MovingPlatform(700, 80, 60, 180, "y", 1.4))
        moving_platforms.append(MovingPlatform(1100, 100, 60, 200, "y", 1.3))
    elif level_num == 12:
        # Final gauntlet — everything
        moving_platforms.append(MovingPlatform(300, 260, 70, 120, "x", 1.5))
        moving_platforms.append(MovingPlatform(600, 200, 70, 100, "y", 1.8))
        moving_platforms.append(MovingPlatform(900, 260, 70, 120, "x", 2.0))
        moving_platforms.append(MovingPlatform(1200, 180, 60, 100, "y", 1.5))
        moving_platforms.append(MovingPlatform(1500, 260, 70, 120, "x", 2.0))

    return tiles, coins, enemies, moving_platforms, flag, player_start, level_width


# ---------------------------------------------------------------------------
# Draw tiles with style
# ---------------------------------------------------------------------------
def draw_tile(surface, rect, camera_x, camera_y):
    x = rect.x - camera_x
    y = rect.y - camera_y
    # Grass on top if no tile directly above (simplified: always draw grass top)
    pygame.draw.rect(surface, BROWN, (x, y, TILE_SIZE, TILE_SIZE))
    pygame.draw.rect(surface, DARK_BROWN, (x + 2, y + 2, TILE_SIZE - 4, TILE_SIZE - 4))
    # Grass top
    pygame.draw.rect(surface, GREEN, (x, y, TILE_SIZE, 8), border_radius=2)
    pygame.draw.rect(surface, DARK_GREEN, (x + 2, y + 2, TILE_SIZE - 4, 4), border_radius=2)


# ---------------------------------------------------------------------------
# Player class
# ---------------------------------------------------------------------------
class Player:
    def __init__(self, x, y):
        self.rect = pygame.Rect(x, y, 28, 36)
        self.vel_x = 0
        self.vel_y = 0
        self.on_ground = False
        self.coyote_timer = 0
        self.jump_buffer = 0
        self.facing = 1  # 1 = right, -1 = left
        self.alive = True
        self.won = False
        self.frame = 0
        self.squash = 1.0  # for squash/stretch animation
        self.lives = 3
        self.score = 0

    def handle_input(self, keys):
        self.vel_x = 0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            self.vel_x = -PLAYER_SPEED
            self.facing = -1
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            self.vel_x = PLAYER_SPEED
            self.facing = 1
        if keys[pygame.K_SPACE] or keys[pygame.K_UP] or keys[pygame.K_w]:
            self.jump_buffer = JUMP_BUFFER

    def jump(self, particles):
        self.vel_y = PLAYER_JUMP_FORCE
        self.coyote_timer = 0
        self.jump_buffer = 0
        self.squash = 0.6
        particles.emit_jump_dust(self.rect.centerx, self.rect.bottom)

    def update(self, tiles, moving_platforms, coins, enemies, flag, particles):
        if not self.alive or self.won:
            return

        self.frame += 1

        # Gravity
        self.vel_y += GRAVITY
        if self.vel_y > MAX_FALL_SPEED:
            self.vel_y = MAX_FALL_SPEED

        # Jump logic (coyote time + buffer)
        if self.on_ground:
            self.coyote_timer = COYOTE_TIME
        else:
            self.coyote_timer -= 1

        if self.jump_buffer > 0:
            self.jump_buffer -= 1
            if self.coyote_timer > 0:
                self.jump(particles)

        # Horizontal movement & collision
        self.rect.x += self.vel_x
        self.on_ground = False
        for tile in tiles:
            if self.rect.colliderect(tile):
                if self.vel_x > 0:
                    self.rect.right = tile.left
                elif self.vel_x < 0:
                    self.rect.left = tile.right

        # Moving platform horizontal carry
        for mp in moving_platforms:
            if self.rect.colliderect(mp.rect):
                if self.vel_x > 0:
                    self.rect.right = mp.rect.left
                elif self.vel_x < 0:
                    self.rect.left = mp.rect.right

        # Vertical movement & collision
        self.rect.y += self.vel_y
        for tile in tiles:
            if self.rect.colliderect(tile):
                if self.vel_y > 0:
                    self.rect.bottom = tile.top
                    self.vel_y = 0
                    self.on_ground = True
                    if self.squash < 0.9:
                        self.squash = 1.3  # land stretch
                elif self.vel_y < 0:
                    self.rect.top = tile.bottom
                    self.vel_y = 0

        for mp in moving_platforms:
            if self.rect.colliderect(mp.rect):
                if self.vel_y > 0:
                    self.rect.bottom = mp.rect.top
                    self.vel_y = 0
                    self.on_ground = True
                    # Carry player with platform
                    self.rect.x += mp.dx
                    self.rect.y += mp.dy
                elif self.vel_y < 0:
                    self.rect.top = mp.rect.bottom
                    self.vel_y = 0

        # Squash/stretch smoothing
        self.squash += (1.0 - self.squash) * 0.2

        # Coin collection
        for coin in coins:
            if not coin.collected and self.rect.colliderect(coin.rect):
                coin.collected = True
                self.score += 100
                particles.emit(coin.rect.centerx, coin.rect.centery,
                               10, YELLOW, 3, 20, 3, 0.05)

        # Enemy collision
        for enemy in enemies:
            if not enemy.alive:
                continue
            if self.rect.colliderect(enemy.rect):
                # Stomp from above
                if self.vel_y > 0 and self.rect.bottom - enemy.rect.top < 20:
                    enemy.alive = False
                    self.vel_y = PLAYER_JUMP_FORCE * 0.6
                    self.score += 200
                    particles.emit(enemy.rect.centerx, enemy.rect.centery,
                                   12, RED, 3, 25, 4, 0.15)
                else:
                    self.die(particles)

        # Flag collision
        if flag and self.rect.colliderect(flag.rect):
            self.won = True
            particles.emit(self.rect.centerx, self.rect.centery,
                           30, YELLOW, 4, 40, 4, 0.05)

        # Fell off the map
        if self.rect.top > 600:
            self.die(particles)

    def die(self, particles):
        particles.emit(self.rect.centerx, self.rect.centery,
                       20, RED, 4, 30, 4, 0.2)
        self.lives -= 1
        self.alive = False

    def draw(self, surface, camera_x, camera_y):
        if not self.alive:
            return
        x = self.rect.x - camera_x
        y = self.rect.y - camera_y
        w = self.rect.width
        h = self.rect.height

        # Apply squash/stretch
        draw_h = int(h * self.squash)
        draw_w = int(w / self.squash)
        dx = (w - draw_w) // 2
        dy = h - draw_h

        # Body
        pygame.draw.rect(surface, BLUE,
                         (x + dx, y + dy, draw_w, draw_h), border_radius=6)
        pygame.draw.rect(surface, (50, 80, 200),
                         (x + dx + 2, y + dy + 2, draw_w - 4, draw_h - 4), border_radius=4)

        # Eyes
        eye_y = y + dy + int(draw_h * 0.25)
        eye_spacing = 4 * self.facing
        lx = x + dx + draw_w // 2 - 5 + eye_spacing
        rx = x + dx + draw_w // 2 + 3 + eye_spacing
        pygame.draw.circle(surface, WHITE, (lx, eye_y), 4)
        pygame.draw.circle(surface, WHITE, (rx, eye_y), 4)
        pygame.draw.circle(surface, BLACK, (lx + self.facing, eye_y + 1), 2)
        pygame.draw.circle(surface, BLACK, (rx + self.facing, eye_y + 1), 2)

        # Running animation — simple leg movement
        if abs(self.vel_x) > 0 and self.on_ground:
            leg_offset = math.sin(self.frame * 0.3) * 4
            pygame.draw.ellipse(surface, (40, 70, 180),
                                (x + dx + 2, y + dy + draw_h - 6 + leg_offset, 8, 6))
            pygame.draw.ellipse(surface, (40, 70, 180),
                                (x + dx + draw_w - 10, y + dy + draw_h - 6 - leg_offset, 8, 6))


# ---------------------------------------------------------------------------
# HUD
# ---------------------------------------------------------------------------
def draw_hud(surface, player, level_num, total_levels):
    font = pygame.font.SysFont("arial", 22, bold=True)
    # Score
    score_surf = font.render(f"Score: {player.score}", True, WHITE)
    surface.blit(score_surf, (15, 12))
    # Lives
    lives_surf = font.render(f"Lives: {player.lives}", True, WHITE)
    surface.blit(lives_surf, (15, 40))
    # Level
    level_surf = font.render(f"Level {level_num}/{total_levels}", True, WHITE)
    surface.blit(level_surf, (SCREEN_WIDTH - level_surf.get_width() - 15, 12))


# ---------------------------------------------------------------------------
# Decorative clouds
# ---------------------------------------------------------------------------
class Cloud:
    def __init__(self, x, y, scale):
        self.x = x
        self.y = y
        self.scale = scale
        self.speed = 0.2 * scale

    def update(self, level_width):
        self.x += self.speed
        if self.x > level_width + 200:
            self.x = -200

    def draw(self, surface, camera_x, camera_y):
        x = self.x - camera_x * 0.3  # parallax
        y = self.y
        s = self.scale
        color = (255, 255, 255, 180)
        pygame.draw.ellipse(surface, WHITE, (x, y, 60 * s, 30 * s))
        pygame.draw.ellipse(surface, WHITE, (x + 20 * s, y - 10 * s, 50 * s, 30 * s))
        pygame.draw.ellipse(surface, WHITE, (x + 40 * s, y, 50 * s, 25 * s))


# ---------------------------------------------------------------------------
# Main game
# ---------------------------------------------------------------------------
def main():
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption("Platformer Adventure")
    clock = pygame.time.Clock()

    total_levels = 12
    current_level = 1
    state = "menu"  # menu, playing, gameover, win

    particles = ParticleSystem()

    # Generate clouds
    def make_clouds(level_width):
        clouds = []
        for _ in range(8):
            clouds.append(Cloud(
                random.randint(0, level_width),
                random.randint(20, 180),
                random.uniform(0.8, 1.8)
            ))
        return clouds

    # Load a level and reset player position
    def load_level(level_num, player=None):
        tiles, coins, enemies, m_platforms, flag, start, lw = build_level(level_num)
        clouds = make_clouds(lw)
        if player is None:
            p = Player(start[0], start[1])
        else:
            p = player
            p.rect.topleft = start
            p.vel_x = 0
            p.vel_y = 0
            p.alive = True
            p.won = False
            p.on_ground = False
        return tiles, coins, enemies, m_platforms, flag, p, clouds, lw

    tiles, coins, enemies, m_platforms, flag, player, clouds, level_width = \
        load_level(current_level)

    frame_count = 0
    death_timer = 0

    while True:
        dt = clock.tick(FPS)
        frame_count += 1
        keys = pygame.key.get_pressed()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if state == "playing":
                        state = "menu"
                    else:
                        pygame.quit()
                        sys.exit()
                if state == "menu":
                    if event.key == pygame.K_RETURN:
                        state = "playing"
                        current_level = 1
                        particles.particles.clear()
                        tiles, coins, enemies, m_platforms, flag, player, clouds, level_width = \
                            load_level(current_level)
                elif state in ("gameover", "win"):
                    if event.key == pygame.K_RETURN:
                        state = "menu"

        # --- Update ---
        if state == "playing":
            player.handle_input(keys)
            for enemy in enemies:
                enemy.update()
            for mp in m_platforms:
                mp.update()
            for coin in coins:
                coin.update(frame_count)
            for cloud in clouds:
                cloud.update(level_width)
            player.update(tiles, m_platforms, coins, enemies, flag, particles)
            particles.update()

            # Player died
            if not player.alive:
                death_timer += 1
                if death_timer > 60:
                    death_timer = 0
                    if player.lives <= 0:
                        state = "gameover"
                    else:
                        # Respawn
                        tiles, coins, enemies, m_platforms, flag, player, clouds, level_width = \
                            load_level(current_level, player)

            # Level complete
            if player.won:
                death_timer += 1
                if death_timer > 90:
                    death_timer = 0
                    if current_level < total_levels:
                        current_level += 1
                        tiles, coins, enemies, m_platforms, flag, player, clouds, level_width = \
                            load_level(current_level, player)
                    else:
                        state = "win"

        # --- Camera ---
        camera_x = player.rect.centerx - SCREEN_WIDTH // 2
        camera_y = 0  # Side-scrolling only
        camera_x = max(0, min(camera_x, level_width - SCREEN_WIDTH))

        # --- Draw ---
        screen.blit(get_gradient(SCREEN_WIDTH, SCREEN_HEIGHT), (0, 0))

        if state == "menu":
            font_big = pygame.font.SysFont("arial", 52, bold=True)
            font_med = pygame.font.SysFont("arial", 26)
            title = font_big.render("Platformer Adventure", True, BLUE)
            sub = font_med.render("Press ENTER to Start", True, DARK_GREY)
            controls = font_med.render("Arrow Keys / WASD to move, Space / Up to jump", True, DARK_GREY)
            screen.blit(title, (SCREEN_WIDTH // 2 - title.get_width() // 2, 180))
            screen.blit(sub, (SCREEN_WIDTH // 2 - sub.get_width() // 2, 280))
            screen.blit(controls, (SCREEN_WIDTH // 2 - controls.get_width() // 2, 330))
            # Draw a little player preview
            preview_player = Player(SCREEN_WIDTH // 2 - 14, 420)
            preview_player.draw(screen, 0, 0)
        elif state == "gameover":
            font_big = pygame.font.SysFont("arial", 52, bold=True)
            font_med = pygame.font.SysFont("arial", 26)
            go = font_big.render("GAME OVER", True, RED)
            score_text = font_med.render(f"Final Score: {player.score}", True, WHITE)
            restart = font_med.render("Press ENTER to return to menu", True, DARK_GREY)
            screen.blit(go, (SCREEN_WIDTH // 2 - go.get_width() // 2, 200))
            screen.blit(score_text, (SCREEN_WIDTH // 2 - score_text.get_width() // 2, 290))
            screen.blit(restart, (SCREEN_WIDTH // 2 - restart.get_width() // 2, 340))
        elif state == "win":
            font_big = pygame.font.SysFont("arial", 52, bold=True)
            font_med = pygame.font.SysFont("arial", 26)
            w = font_big.render("YOU WIN!", True, YELLOW)
            score_text = font_med.render(f"Final Score: {player.score}", True, WHITE)
            restart = font_med.render("Press ENTER to return to menu", True, DARK_GREY)
            screen.blit(w, (SCREEN_WIDTH // 2 - w.get_width() // 2, 200))
            screen.blit(score_text, (SCREEN_WIDTH // 2 - score_text.get_width() // 2, 290))
            screen.blit(restart, (SCREEN_WIDTH // 2 - restart.get_width() // 2, 340))
        else:
            # Game world
            for cloud in clouds:
                cloud.draw(screen, camera_x, camera_y)
            for tile in tiles:
                draw_tile(screen, tile, camera_x, camera_y)
            for mp in m_platforms:
                mp.draw(screen, camera_x, camera_y)
            for coin in coins:
                coin.draw(screen, camera_x, camera_y, frame_count)
            for enemy in enemies:
                enemy.draw(screen, camera_x, camera_y)
            if flag:
                flag.draw(screen, camera_x, camera_y, frame_count)
            player.draw(screen, camera_x, camera_y)
            particles.draw(screen, camera_x, camera_y)
            draw_hud(screen, player, current_level, total_levels)

        pygame.display.flip()


if __name__ == "__main__":
    main()
