"""Create the offline icon sprite from lucide-static 0.468.0 (ISC / MIT)."""
import re
from pathlib import Path

names = """activity alarm-clock arrow-up-right badge-check banknote blocks box briefcase-business
calendar-days chart-no-axes-combined chart-pie check check-check chevron-down chevron-left chevron-right
circle-alert circle-check circle-help circle-x clipboard-check clipboard-list clock-3 cloud cloud-check
cloud-off coins copy crosshair database download external-link file-check-2 file-text filter fingerprint
flask-conical globe hand-coins hand-heart heart-pulse hexagon history house info landmark layers link-2
list list-checks locate-fixed lock-keyhole map map-pin map-pinned maximize-2 menu message-square
minimize-2 minus network notebook-pen package package-check package-open panels-top-left pencil
pie-chart plus printer qr-code receipt-text refresh-cw rotate-ccw route scale scan-line search send
shield-check shield-alert shopping-basket sliders-horizontal smartphone store table-properties
target triangle-alert truck user-check user-plus users-round wallet wifi wifi-off wrench x zoom-in
chart-column-big building-2 boxes database-zap book-open globe-lock scan-search calendar-check
file-search microscope clipboard-pen square-check-big circle-dot circle-dashed scroll-text lightbulb
receipt handshake ticket-check hard-hat map-pin-check badge-dollar-sign navigation storefront
chart-column list-filter eye undo-2 hand-helping accessibility circle-percent focus map-pin-plus
calculator mouse-pointer-click list-ordered panel-left share-2 signpost contact round-percent
chart-line radar monitor-check calculator tent-tree square-pen scan-text file-clock""".split()
parts=['<svg xmlns="http://www.w3.org/2000/svg"><!-- Lucide 0.468.0, see lucide-license.txt -->']
for name in sorted(set(names)):
    source = Path(f".local/vendor/package/icons/{name}.svg")
    if not source.exists():
        print("No icon", name)
        continue
    content = source.read_text().split('stroke-linejoin="round"')[1].split('>',1)[1].split("</svg>")[0]
    content = re.sub(r"\s+", " ", content.strip())
    parts.append(f'<symbol id="{name}" viewBox="0 0 24 24">{content}</symbol>')
Path("web/assets/icons.svg").write_text("".join(parts)+"</svg>")
