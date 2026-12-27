#!/usr/bin/env python3
"""Pack the Portal HTML page into a top-level XML SVG for jsDelivr hosting.

jsDelivr serves .html as text/plain but .svg as image/svg+xml, and a top-level SVG
executes scripts. The SVG document is XML, so this converts the body markup to
well-formed XHTML inside a foreignObject and installs the small DOM shims the
Portal loader needs (document.body, createElement script namespace, service-worker URL).
"""
import html
import os
import re
import sys
import xml.dom.minidom

XHTML = "http://www.w3.org/1999/xhtml"

SHIM = """
// --- Portal SVG document shims ---
(function () {
  var XHTML = 'http://www.w3.org/1999/xhtml';
  var svgCreate = document.createElement.bind(document);
  document.createElement = function (tag) {
    try { return document.createElementNS(XHTML, tag); }
    catch (e) { return svgCreate(tag); }
  };
  var body = document.getElementById('svg-body');
  if (body) {
    try {
      Object.defineProperty(document, 'body', {
        configurable: true,
        get: function () { return body; }
      });
    } catch (e) {}
  }
  try {
    window.portalCoiWorkerUrl = new URL('coi-serviceworker.js', document.baseURI || window.location.href).href;
  } catch (e) {}
})();
"""


def well_formed_xhtml(markup):
    # Our template only uses a few HTML void elements.
    for void in ("br", "hr", "img", "input", "meta", "link", "source", "area", "base", "col", "embed", "param", "track", "wbr"):
        markup = re.sub(r"<" + void + r"((?:\s[^<>]*?)?)\s*/?>", lambda m: "<" + void + m.group(1) + "/>",
                        markup, flags=re.I)
    # XML requires a value for every attribute; our HTML uses bare boolean attrs.
    for boolean in ("hidden", "disabled", "checked", "selected", "readonly", "required", "open",
                    "multiple", "novalidate", "allowfullscreen", "autoplay", "controls", "loop",
                    "muted", "playsinline", "default", "defer", "async", "nomodule", "reversed",
                    "ismap", "itemscope", "inert", "autofocus"):
        markup = re.sub(r"(<[^<>]*?)\s+" + boolean + r"(?=[\s/>])(?![^<>]*?=)",
                        lambda m, b=boolean: m.group(1) + ' ' + b + '="' + b + '"', markup, flags=re.I)
    return markup


def main(src, dst):
    page = open(src, encoding="utf-8").read()
    styles = re.findall(r"<style[^>]*>(.*?)</style>", page, re.S | re.I)
    body_match = re.search(r"<body[^>]*>(.*?)</body>", page, re.S | re.I)
    if not body_match:
        raise SystemExit("no <body> in " + src)
    body = body_match.group(1)

    scripts = []
    for m in re.finditer(r"<script([^>]*)>(.*?)</script>", page, re.S | re.I):
        attrs, content = m.group(1), m.group(2)
        src_match = re.search(r'\bsrc\s*=\s*["\']([^"\']+)["\']', attrs, re.I)
        if src_match:
            src_attr = src_match.group(1)
            script_path = os.path.join(os.path.dirname(os.path.abspath(src)), src_attr)
            if not os.path.isfile(script_path):
                raise SystemExit("cannot inline external script: " + src_attr)
            scripts.append(open(script_path, encoding="utf-8").read())
        else:
            scripts.append(content)
    if not scripts:
        raise SystemExit("no scripts found in " + src)
    for script in scripts:
        if "]]>" in script:
            raise SystemExit("script contains ]]> and cannot be placed in a CDATA section")
    for css in styles:
        if "]]>" in css:
            raise SystemExit("style contains ]]> and cannot be placed in a CDATA section")

    markup = re.sub(r"<script[^>]*>.*?</script>", "", body, flags=re.S | re.I)
    markup = well_formed_xhtml(markup)
    markup = "\n".join(line.rstrip() for line in markup.splitlines())
    combined = SHIM + "\n" + "\n;\n".join(scripts)

    css_parts = ["<style><![CDATA[\n" + css.rstrip() + "\n]]></style>" for css in styles]
    # Validate the XHTML fragment by wrapping it in the final SVG below.
    svg = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"\n'
        '     width="100%" height="100%" style="width:100vw;height:100vh;display:block;background:#070b0e">\n'
        '  <title>PORTAL // Webport Edition</title>\n'
        '  <foreignObject x="0" y="0" width="100%" height="100%">\n'
        '    <body xmlns="' + XHTML + '" id="svg-body">\n'
        '      ' + "\n      ".join(css_parts) + "\n"
        + markup + "\n"
        '    </body>\n'
        '  </foreignObject>\n'
        '  <script type="application/ecmascript"><![CDATA[\n'
        + combined.rstrip() + "\n"
        '  ]]></script>\n'
        '</svg>\n'
    )
    try:
        xml.dom.minidom.parseString(svg.encode("utf-8"))
    except Exception as e:
        raise SystemExit("generated SVG is not well-formed XML: {0}".format(e))
    with open(dst, "w", encoding="utf-8") as f:
        f.write(svg)
    print("wrote {0} ({1:.1f} KB) - {2} style block(s), {3} script block(s)".format(
        dst, os.path.getsize(dst) / 1024.0, len(styles), len(scripts)))


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        print("usage: make_portal_svg.py index.html [index.svg]")
        raise SystemExit(2)
    source = sys.argv[1]
    target = sys.argv[2] if len(sys.argv) == 3 else os.path.splitext(source)[0] + ".svg"
    if os.path.abspath(source) == os.path.abspath(target):
        raise SystemExit("refusing to overwrite the input")
    main(source, target)
