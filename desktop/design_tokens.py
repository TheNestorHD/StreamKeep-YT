"""StreamKeep's original Fluent-inspired dark desktop tokens (MIT)."""

BG = "#202020"
PANEL = "#282828"
CARD = "#2D2D2D"
INPUT = "#242424"
STROKE = "#454545"
CONTROL_STROKE = "#808080"
TEXT = "#F5F5F5"
MUTED = "#BDBDBD"
ACCENT = "#60CDFF"
ON_ACCENT = "#10202A"
ACCENT_HOVER = "#84D9FF"
ACCENT_PRESSED = "#4AB8E7"
HOVER = "#383838"
PRESSED = "#303030"
SUCCESS = "#6CCB9A"
WARNING = "#FCE100"
DANGER = "#FF99A4"
DISABLED = "#969696"

RADIUS_SMALL = 4
RADIUS_MEDIUM = 8
RADIUS_LARGE = 12
SPACE_SMALL = 8
SPACE_MEDIUM = 16
SPACE_LARGE = 32
COMPACT_WIDTH = 768
PAGES = ("Canales", "Grabaciones", "Configuración", "Registro", "Acerca de")


def navigation_layout(width):
    return "compact" if width < COMPACT_WIDTH else "sidebar"


def contrast_ratio(first, second):
    def luminance(color):
        values = [int(color[i:i+2],16)/255 for i in (1,3,5)]
        linear = [v/12.92 if v <= 0.04045 else ((v+0.055)/1.055)**2.4 for v in values]
        return sum(a*b for a,b in zip(linear,(0.2126,0.7152,0.0722)))
    a,b = sorted((luminance(first),luminance(second)),reverse=True)
    return (a+0.05)/(b+0.05)
