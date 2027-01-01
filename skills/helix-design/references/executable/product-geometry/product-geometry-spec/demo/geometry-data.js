window.PRODUCT_SPEC_REPORT = {
  "content_fixture_sha256": "ac8a08bbd1001493035414f38dd0735258934cca8c9e1df74655f3bf54483cbd",
  "generator": "helix-product-geometry-spec-core",
  "resized": {
    "datums": [
      {
        "definition": "Lower guided-shoulder seating face",
        "id": "A",
        "role": "mounting-face"
      },
      {
        "definition": "Vertical plane through the cap and stem centres",
        "id": "B",
        "role": "centre-plane"
      }
    ],
    "dimensions": [
      {
        "datum": "B",
        "display": "14.00 ±0.10 mm",
        "id": "cap-width",
        "label": "Cap section width",
        "limits": "13.90…14.10 mm",
        "lower_mm": "13.90",
        "nominal_mm": "14.00",
        "primitive": "cap-section-width",
        "role": "overall-width",
        "symbol": "W",
        "tolerance_id": "general-linear",
        "unit": "mm",
        "upper_mm": "14.10"
      },
      {
        "datum": "A",
        "display": "8.00 +0.10/−0.00 mm",
        "id": "cap-height",
        "label": "Selected cap height above datum A",
        "limits": "8.00…8.10 mm",
        "lower_mm": "8.00",
        "nominal_mm": "8.00",
        "primitive": "cap-section-height",
        "role": "selected-height",
        "symbol": "H",
        "tolerance_id": "guided-height",
        "unit": "mm",
        "upper_mm": "8.10"
      },
      {
        "datum": "B",
        "display": "4.00 ±0.10 mm",
        "id": "stem-width",
        "label": "Guided stem width",
        "limits": "3.90…4.10 mm",
        "lower_mm": "3.90",
        "nominal_mm": "4.00",
        "primitive": "stem-guide",
        "role": "guided-stem-width",
        "symbol": "S",
        "tolerance_id": "general-linear",
        "unit": "mm",
        "upper_mm": "4.10"
      },
      {
        "datum": "A",
        "display": "3.20 +0.15/−0.05 mm",
        "id": "stem-travel",
        "label": "Stem travel to guided stop",
        "limits": "3.15…3.35 mm",
        "lower_mm": "3.15",
        "nominal_mm": "3.20",
        "primitive": "travel-rule",
        "role": "selected-travel",
        "symbol": "T",
        "tolerance_id": "travel-limit",
        "unit": "mm",
        "upper_mm": "3.35"
      },
      {
        "datum": "B",
        "display": "19.05 ±0.05 mm",
        "id": "key-pitch",
        "label": "Adjacent key centre pitch",
        "limits": "19.00…19.10 mm",
        "lower_mm": "19.00",
        "nominal_mm": "19.05",
        "primitive": "pitch-rule",
        "role": "repeated-spacing",
        "symbol": "P",
        "tolerance_id": "pitch-registry",
        "unit": "mm",
        "upper_mm": "19.10"
      },
      {
        "datum": "B",
        "display": "2.75 +0.08/−0.02 mm",
        "id": "shoulder-offset",
        "label": "Connector shoulder offset from datum B",
        "limits": "2.73…2.83 mm",
        "lower_mm": "2.73",
        "nominal_mm": "2.75",
        "primitive": "shoulder-guide",
        "role": "connector-location",
        "symbol": "O",
        "tolerance_id": "shoulder-location",
        "unit": "mm",
        "upper_mm": "2.83"
      },
      {
        "datum": "A",
        "display": "0.30 ±0.02 mm",
        "id": "blade-thickness",
        "label": "Offset contact blade thickness",
        "limits": "0.28…0.32 mm",
        "lower_mm": "0.28",
        "nominal_mm": "0.30",
        "primitive": "contact-blade",
        "role": "contact-thickness",
        "symbol": "B",
        "tolerance_id": "blade-stock",
        "unit": "mm",
        "upper_mm": "0.32"
      }
    ],
    "drawing_scale": "4:1",
    "generator": "helix-product-geometry-spec-core",
    "layout": "spec-led",
    "notes": {
      "description": "Original synthetic three-variant key module for a bench fitting experiment; not a certified manufacturing drawing.",
      "inspection": "Clean datum A before comparison. The extended guided shoulder is intentionally asymmetric; do not mirror it to make the drawing appear balanced. These synthetic values support interface verification only and are not toolmaking instructions or a production certification.",
      "section": "Section A—A follows the guided shoulder and leaves the offset contact blade visible."
    },
    "part_id": "k3-bench-key-module",
    "physical_scale": "1.25",
    "physical_sheet_mm": {
      "height": "150",
      "width": "225"
    },
    "projection": "third-angle",
    "selected_variant": {
      "fitting_intent": "Middle cap and nominal travel for the reference stop",
      "id": "standard",
      "label": "Standard / 8 mm cap"
    },
    "svg": {
      "attrs": {
        "aria-labelledby": "part-title part-desc",
        "data-dimension-precision": "2",
        "data-drawing-scale": "4:1",
        "data-layout": "spec-led",
        "data-part-id": "k3-bench-key-module",
        "data-units": "mm",
        "data-variant": "standard",
        "font-size": "2.4",
        "height": "150mm",
        "role": "img",
        "viewBox": "0 0 180 120",
        "width": "225mm"
      },
      "children": [
        {
          "attrs": {
            "id": "part-title"
          },
          "children": [],
          "tag": "title",
          "text": "K3 bench calibration key module — standard"
        },
        {
          "attrs": {
            "id": "part-desc"
          },
          "children": [],
          "tag": "desc",
          "text": "Third-angle section A—A at 4:1. Original synthetic three-variant key module for a bench fitting experiment; not a certified manufacturing drawing."
        },
        {
          "attrs": {
            "data-primitive": "drawing-sheet",
            "data-role": "sheet-boundary",
            "fill": "#ffffff",
            "height": "119",
            "width": "179",
            "x": "0.5",
            "y": "0.5"
          },
          "children": [],
          "tag": "rect"
        },
        {
          "attrs": {
            "data-content-id": "registration",
            "data-role": "drawing-registration",
            "x": "6",
            "y": "10"
          },
          "children": [],
          "tag": "text",
          "text": "K3 / R3 / SECTION A—A / THIRD-ANGLE / 4:1"
        },
        {
          "attrs": {
            "data-layout": "spec-led",
            "id": "part-section",
            "transform": "translate(0 0)"
          },
          "children": [
            {
              "attrs": {
                "data-dimension-id": "cap-width",
                "data-height-role": "cap-section-height",
                "data-primitive": "cap-section-width",
                "data-role": "selected-cap",
                "height": "32",
                "width": "56",
                "x": "6",
                "y": "28"
              },
              "children": [],
              "tag": "rect"
            },
            {
              "attrs": {
                "data-dimension-id": "stem-width",
                "data-primitive": "stem-guide",
                "data-role": "guided-stem",
                "data-travel-role": "travel-rule",
                "height": "12.8",
                "width": "16",
                "x": "26",
                "y": "60"
              },
              "children": [],
              "tag": "rect"
            },
            {
              "attrs": {
                "data-dimension-id": "blade-thickness",
                "data-location-role": "shoulder-guide",
                "data-primitive": "contact-blade",
                "data-role": "offset-contact",
                "height": "12.8",
                "width": "1.2",
                "x": "45",
                "y": "60"
              },
              "children": [],
              "tag": "rect"
            },
            {
              "attrs": {
                "data-dimension-id": "shoulder-offset",
                "data-role": "shoulder-offset-dimension",
                "x1": "34",
                "x2": "45",
                "y1": "58",
                "y2": "58"
              },
              "children": [],
              "tag": "line"
            },
            {
              "attrs": {
                "data-role": "datum-b-centre-plane",
                "stroke-dasharray": "3 2",
                "x1": "34",
                "x2": "34",
                "y1": "24",
                "y2": "74.8"
              },
              "children": [],
              "tag": "line"
            },
            {
              "attrs": {
                "data-role": "datum-a-mounting-face",
                "stroke-width": "0.8",
                "x1": "6",
                "x2": "62",
                "y1": "60",
                "y2": "60"
              },
              "children": [],
              "tag": "line"
            },
            {
              "attrs": {
                "data-dimension-id": "cap-width",
                "data-role": "width-dimension",
                "x1": "6",
                "x2": "62",
                "y1": "25",
                "y2": "25"
              },
              "children": [],
              "tag": "line"
            },
            {
              "attrs": {
                "data-role": "width-tick",
                "x1": "6",
                "x2": "6",
                "y1": "24",
                "y2": "26"
              },
              "children": [],
              "tag": "line"
            },
            {
              "attrs": {
                "data-role": "width-tick",
                "x1": "62",
                "x2": "62",
                "y1": "24",
                "y2": "26"
              },
              "children": [],
              "tag": "line"
            },
            {
              "attrs": {
                "data-dimension-id": "cap-height",
                "data-role": "height-dimension",
                "x1": "65",
                "x2": "65",
                "y1": "28",
                "y2": "60"
              },
              "children": [],
              "tag": "line"
            },
            {
              "attrs": {
                "data-dimension-id": "stem-travel",
                "data-role": "travel-dimension",
                "x1": "45",
                "x2": "45",
                "y1": "60",
                "y2": "72.8"
              },
              "children": [],
              "tag": "line"
            },
            {
              "attrs": {
                "data-dimension-id": "key-pitch",
                "data-role": "pitch-dimension",
                "x1": "34",
                "x2": "110.2",
                "y1": "8",
                "y2": "8"
              },
              "children": [],
              "tag": "line"
            },
            {
              "attrs": {
                "data-role": "pitch-origin-tick",
                "x1": "34",
                "x2": "34",
                "y1": "6",
                "y2": "10"
              },
              "children": [],
              "tag": "line"
            },
            {
              "attrs": {
                "data-role": "pitch-next-centre-tick",
                "x1": "110.2",
                "x2": "110.2",
                "y1": "6",
                "y2": "10"
              },
              "children": [],
              "tag": "line"
            },
            {
              "attrs": {
                "data-role": "adjacent-centre-projection",
                "stroke-dasharray": "2 2",
                "x1": "110.2",
                "x2": "110.2",
                "y1": "11",
                "y2": "24"
              },
              "children": [],
              "tag": "line"
            },
            {
              "attrs": {
                "data-content-id": "dimension-cap-width",
                "data-role": "width-value",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "middle",
                "x": "34",
                "y": "24"
              },
              "children": [],
              "tag": "text",
              "text": "14.00 ±0.10 mm"
            },
            {
              "attrs": {
                "data-content-id": "dimension-cap-height",
                "data-role": "height-value",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "x": "8",
                "y": "44"
              },
              "children": [],
              "tag": "text",
              "text": "8.00 +0.10/−0.00 mm"
            },
            {
              "attrs": {
                "data-content-id": "dimension-key-pitch",
                "data-role": "pitch-value",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "middle",
                "x": "72.1",
                "y": "6"
              },
              "children": [],
              "tag": "text",
              "text": "19.05 ±0.05 mm"
            },
            {
              "attrs": {
                "data-content-id": "datum-a",
                "data-role": "datum-label",
                "text-anchor": "middle",
                "x": "34",
                "y": "77.8"
              },
              "children": [],
              "tag": "text",
              "text": "A"
            },
            {
              "attrs": {
                "data-content-id": "datum-b",
                "data-role": "datum-label",
                "x": "38",
                "y": "77.8"
              },
              "children": [],
              "tag": "text",
              "text": "B"
            }
          ],
          "tag": "g"
        },
        {
          "attrs": {
            "data-content-id": "spec-label-cap-width",
            "data-role": "spec-label",
            "font-size": "1.6",
            "x": "122",
            "y": "18"
          },
          "children": [],
          "tag": "text",
          "text": "Cap section width"
        },
        {
          "attrs": {
            "data-content-id": "spec-value-cap-width",
            "data-role": "spec-value",
            "font-family": "monospace",
            "font-size": "2.0",
            "font-variant-numeric": "tabular-nums",
            "text-anchor": "end",
            "x": "174",
            "y": "21"
          },
          "children": [],
          "tag": "text",
          "text": "14.00 ±0.10 mm"
        },
        {
          "attrs": {
            "data-content-id": "spec-label-cap-height",
            "data-role": "spec-label",
            "font-size": "1.6",
            "x": "122",
            "y": "26"
          },
          "children": [],
          "tag": "text",
          "text": "Selected cap height above datum A"
        },
        {
          "attrs": {
            "data-content-id": "spec-value-cap-height",
            "data-role": "spec-value",
            "font-family": "monospace",
            "font-size": "2.0",
            "font-variant-numeric": "tabular-nums",
            "text-anchor": "end",
            "x": "174",
            "y": "29"
          },
          "children": [],
          "tag": "text",
          "text": "8.00 +0.10/−0.00 mm"
        },
        {
          "attrs": {
            "data-content-id": "spec-label-stem-width",
            "data-role": "spec-label",
            "font-size": "1.6",
            "x": "122",
            "y": "34"
          },
          "children": [],
          "tag": "text",
          "text": "Guided stem width"
        },
        {
          "attrs": {
            "data-content-id": "spec-value-stem-width",
            "data-role": "spec-value",
            "font-family": "monospace",
            "font-size": "2.0",
            "font-variant-numeric": "tabular-nums",
            "text-anchor": "end",
            "x": "174",
            "y": "37"
          },
          "children": [],
          "tag": "text",
          "text": "4.00 ±0.10 mm"
        },
        {
          "attrs": {
            "data-content-id": "spec-label-stem-travel",
            "data-role": "spec-label",
            "font-size": "1.6",
            "x": "122",
            "y": "42"
          },
          "children": [],
          "tag": "text",
          "text": "Stem travel to guided stop"
        },
        {
          "attrs": {
            "data-content-id": "spec-value-stem-travel",
            "data-role": "spec-value",
            "font-family": "monospace",
            "font-size": "2.0",
            "font-variant-numeric": "tabular-nums",
            "text-anchor": "end",
            "x": "174",
            "y": "45"
          },
          "children": [],
          "tag": "text",
          "text": "3.20 +0.15/−0.05 mm"
        },
        {
          "attrs": {
            "data-content-id": "spec-label-key-pitch",
            "data-role": "spec-label",
            "font-size": "1.6",
            "x": "122",
            "y": "50"
          },
          "children": [],
          "tag": "text",
          "text": "Adjacent key centre pitch"
        },
        {
          "attrs": {
            "data-content-id": "spec-value-key-pitch",
            "data-role": "spec-value",
            "font-family": "monospace",
            "font-size": "2.0",
            "font-variant-numeric": "tabular-nums",
            "text-anchor": "end",
            "x": "174",
            "y": "53"
          },
          "children": [],
          "tag": "text",
          "text": "19.05 ±0.05 mm"
        },
        {
          "attrs": {
            "data-content-id": "spec-label-shoulder-offset",
            "data-role": "spec-label",
            "font-size": "1.6",
            "x": "122",
            "y": "58"
          },
          "children": [],
          "tag": "text",
          "text": "Connector shoulder offset from datum B"
        },
        {
          "attrs": {
            "data-content-id": "spec-value-shoulder-offset",
            "data-role": "spec-value",
            "font-family": "monospace",
            "font-size": "2.0",
            "font-variant-numeric": "tabular-nums",
            "text-anchor": "end",
            "x": "174",
            "y": "61"
          },
          "children": [],
          "tag": "text",
          "text": "2.75 +0.08/−0.02 mm"
        },
        {
          "attrs": {
            "data-content-id": "spec-label-blade-thickness",
            "data-role": "spec-label",
            "font-size": "1.6",
            "x": "122",
            "y": "66"
          },
          "children": [],
          "tag": "text",
          "text": "Offset contact blade thickness"
        },
        {
          "attrs": {
            "data-content-id": "spec-value-blade-thickness",
            "data-role": "spec-value",
            "font-family": "monospace",
            "font-size": "2.0",
            "font-variant-numeric": "tabular-nums",
            "text-anchor": "end",
            "x": "174",
            "y": "69"
          },
          "children": [],
          "tag": "text",
          "text": "0.30 ±0.02 mm"
        },
        {
          "attrs": {
            "data-content-id": "selected-variant",
            "data-role": "selected-variant",
            "font-size": "3.4",
            "font-weight": "700",
            "x": "6",
            "y": "84"
          },
          "children": [],
          "tag": "text",
          "text": "Standard / 8 mm cap"
        },
        {
          "attrs": {
            "data-content-id": "fitting-intent",
            "data-role": "fitting-intent",
            "font-size": "2.4",
            "x": "6",
            "y": "90"
          },
          "children": [],
          "tag": "text",
          "text": "Middle cap and nominal travel for the reference stop"
        },
        {
          "attrs": {
            "data-content-id": "inspection-note",
            "data-max-width-mm": "62",
            "data-role": "inspection-note",
            "font-size": "2.3",
            "x": "6",
            "y": "97"
          },
          "children": [
            {
              "attrs": {
                "dy": "0",
                "x": "6"
              },
              "children": [],
              "tag": "tspan",
              "text": "Clean datum A before comparison. The extended"
            },
            {
              "attrs": {
                "dy": "3.105",
                "x": "6"
              },
              "children": [],
              "tag": "tspan",
              "text": "guided shoulder is intentionally asymmetric; do not"
            },
            {
              "attrs": {
                "dy": "3.105",
                "x": "6"
              },
              "children": [],
              "tag": "tspan",
              "text": "mirror it to make the drawing appear balanced. These"
            },
            {
              "attrs": {
                "dy": "3.105",
                "x": "6"
              },
              "children": [],
              "tag": "tspan",
              "text": "synthetic values support interface verification only"
            },
            {
              "attrs": {
                "dy": "3.105",
                "x": "6"
              },
              "children": [],
              "tag": "tspan",
              "text": "and are not toolmaking instructions or a production"
            },
            {
              "attrs": {
                "dy": "3.105",
                "x": "6"
              },
              "children": [],
              "tag": "tspan",
              "text": "certification."
            }
          ],
          "tag": "text"
        }
      ],
      "tag": "svg"
    },
    "variant_id": "standard",
    "version": "1.0.0",
    "view_box": "0 0 180 120"
  },
  "states": {
    "geometry-led": {
      "extended": {
        "datums": [
          {
            "definition": "Lower guided-shoulder seating face",
            "id": "A",
            "role": "mounting-face"
          },
          {
            "definition": "Vertical plane through the cap and stem centres",
            "id": "B",
            "role": "centre-plane"
          }
        ],
        "dimensions": [
          {
            "datum": "B",
            "display": "14.00 ±0.10 mm",
            "id": "cap-width",
            "label": "Cap section width",
            "limits": "13.90…14.10 mm",
            "lower_mm": "13.90",
            "nominal_mm": "14.00",
            "primitive": "cap-section-width",
            "role": "overall-width",
            "symbol": "W",
            "tolerance_id": "general-linear",
            "unit": "mm",
            "upper_mm": "14.10"
          },
          {
            "datum": "A",
            "display": "10.00 +0.10/−0.00 mm",
            "id": "cap-height",
            "label": "Selected cap height above datum A",
            "limits": "10.00…10.10 mm",
            "lower_mm": "10.00",
            "nominal_mm": "10.00",
            "primitive": "cap-section-height",
            "role": "selected-height",
            "symbol": "H",
            "tolerance_id": "guided-height",
            "unit": "mm",
            "upper_mm": "10.10"
          },
          {
            "datum": "B",
            "display": "4.00 ±0.10 mm",
            "id": "stem-width",
            "label": "Guided stem width",
            "limits": "3.90…4.10 mm",
            "lower_mm": "3.90",
            "nominal_mm": "4.00",
            "primitive": "stem-guide",
            "role": "guided-stem-width",
            "symbol": "S",
            "tolerance_id": "general-linear",
            "unit": "mm",
            "upper_mm": "4.10"
          },
          {
            "datum": "A",
            "display": "4.00 +0.15/−0.05 mm",
            "id": "stem-travel",
            "label": "Stem travel to guided stop",
            "limits": "3.95…4.15 mm",
            "lower_mm": "3.95",
            "nominal_mm": "4.00",
            "primitive": "travel-rule",
            "role": "selected-travel",
            "symbol": "T",
            "tolerance_id": "travel-limit",
            "unit": "mm",
            "upper_mm": "4.15"
          },
          {
            "datum": "B",
            "display": "19.05 ±0.05 mm",
            "id": "key-pitch",
            "label": "Adjacent key centre pitch",
            "limits": "19.00…19.10 mm",
            "lower_mm": "19.00",
            "nominal_mm": "19.05",
            "primitive": "pitch-rule",
            "role": "repeated-spacing",
            "symbol": "P",
            "tolerance_id": "pitch-registry",
            "unit": "mm",
            "upper_mm": "19.10"
          },
          {
            "datum": "B",
            "display": "2.75 +0.08/−0.02 mm",
            "id": "shoulder-offset",
            "label": "Connector shoulder offset from datum B",
            "limits": "2.73…2.83 mm",
            "lower_mm": "2.73",
            "nominal_mm": "2.75",
            "primitive": "shoulder-guide",
            "role": "connector-location",
            "symbol": "O",
            "tolerance_id": "shoulder-location",
            "unit": "mm",
            "upper_mm": "2.83"
          },
          {
            "datum": "A",
            "display": "0.30 ±0.02 mm",
            "id": "blade-thickness",
            "label": "Offset contact blade thickness",
            "limits": "0.28…0.32 mm",
            "lower_mm": "0.28",
            "nominal_mm": "0.30",
            "primitive": "contact-blade",
            "role": "contact-thickness",
            "symbol": "B",
            "tolerance_id": "blade-stock",
            "unit": "mm",
            "upper_mm": "0.32"
          }
        ],
        "drawing_scale": "4:1",
        "generator": "helix-product-geometry-spec-core",
        "layout": "geometry-led",
        "notes": {
          "description": "Original synthetic three-variant key module for a bench fitting experiment; not a certified manufacturing drawing.",
          "inspection": "Clean datum A before comparison. The extended guided shoulder is intentionally asymmetric; do not mirror it to make the drawing appear balanced. These synthetic values support interface verification only and are not toolmaking instructions or a production certification.",
          "section": "Section A—A follows the guided shoulder and leaves the offset contact blade visible."
        },
        "part_id": "k3-bench-key-module",
        "physical_scale": "1",
        "physical_sheet_mm": {
          "height": "120",
          "width": "180"
        },
        "projection": "third-angle",
        "selected_variant": {
          "fitting_intent": "Tall asymmetric shoulder and full travel for the deep bench stop",
          "id": "extended",
          "label": "Extended / 10 mm guided cap"
        },
        "svg": {
          "attrs": {
            "aria-labelledby": "part-title part-desc",
            "data-dimension-precision": "2",
            "data-drawing-scale": "4:1",
            "data-layout": "geometry-led",
            "data-part-id": "k3-bench-key-module",
            "data-units": "mm",
            "data-variant": "extended",
            "font-size": "2.4",
            "height": "120mm",
            "role": "img",
            "viewBox": "0 0 180 120",
            "width": "180mm"
          },
          "children": [
            {
              "attrs": {
                "id": "part-title"
              },
              "children": [],
              "tag": "title",
              "text": "K3 bench calibration key module — extended"
            },
            {
              "attrs": {
                "id": "part-desc"
              },
              "children": [],
              "tag": "desc",
              "text": "Third-angle section A—A at 4:1. Original synthetic three-variant key module for a bench fitting experiment; not a certified manufacturing drawing."
            },
            {
              "attrs": {
                "data-primitive": "drawing-sheet",
                "data-role": "sheet-boundary",
                "fill": "#ffffff",
                "height": "119",
                "width": "179",
                "x": "0.5",
                "y": "0.5"
              },
              "children": [],
              "tag": "rect"
            },
            {
              "attrs": {
                "data-content-id": "registration",
                "data-role": "drawing-registration",
                "x": "6",
                "y": "10"
              },
              "children": [],
              "tag": "text",
              "text": "K3 / R3 / SECTION A—A / THIRD-ANGLE / 4:1"
            },
            {
              "attrs": {
                "data-layout": "geometry-led",
                "id": "part-section",
                "transform": "translate(12 -2)"
              },
              "children": [
                {
                  "attrs": {
                    "data-dimension-id": "cap-width",
                    "data-height-role": "cap-section-height",
                    "data-primitive": "cap-section-width",
                    "data-role": "selected-cap",
                    "height": "40",
                    "width": "56",
                    "x": "6",
                    "y": "20"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "stem-width",
                    "data-primitive": "stem-guide",
                    "data-role": "guided-stem",
                    "data-travel-role": "travel-rule",
                    "height": "16",
                    "width": "16",
                    "x": "26",
                    "y": "60"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "blade-thickness",
                    "data-location-role": "shoulder-guide",
                    "data-primitive": "contact-blade",
                    "data-role": "offset-contact",
                    "height": "16",
                    "width": "1.2",
                    "x": "45",
                    "y": "60"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "shoulder-offset",
                    "data-role": "shoulder-offset-dimension",
                    "x1": "34",
                    "x2": "45",
                    "y1": "58",
                    "y2": "58"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "datum-b-centre-plane",
                    "stroke-dasharray": "3 2",
                    "x1": "34",
                    "x2": "34",
                    "y1": "16",
                    "y2": "78"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "datum-a-mounting-face",
                    "stroke-width": "0.8",
                    "x1": "6",
                    "x2": "62",
                    "y1": "60",
                    "y2": "60"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "cap-width",
                    "data-role": "width-dimension",
                    "x1": "6",
                    "x2": "62",
                    "y1": "17",
                    "y2": "17"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "width-tick",
                    "x1": "6",
                    "x2": "6",
                    "y1": "16",
                    "y2": "18"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "width-tick",
                    "x1": "62",
                    "x2": "62",
                    "y1": "16",
                    "y2": "18"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "cap-height",
                    "data-role": "height-dimension",
                    "x1": "65",
                    "x2": "65",
                    "y1": "20",
                    "y2": "60"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "stem-travel",
                    "data-role": "travel-dimension",
                    "x1": "45",
                    "x2": "45",
                    "y1": "60",
                    "y2": "76"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "key-pitch",
                    "data-role": "pitch-dimension",
                    "x1": "34",
                    "x2": "110.2",
                    "y1": "8",
                    "y2": "8"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "pitch-origin-tick",
                    "x1": "34",
                    "x2": "34",
                    "y1": "6",
                    "y2": "10"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "pitch-next-centre-tick",
                    "x1": "110.2",
                    "x2": "110.2",
                    "y1": "6",
                    "y2": "10"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "adjacent-centre-projection",
                    "stroke-dasharray": "2 2",
                    "x1": "110.2",
                    "x2": "110.2",
                    "y1": "11",
                    "y2": "24"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-cap-width",
                    "data-role": "width-value",
                    "font-variant-numeric": "tabular-nums",
                    "text-anchor": "middle",
                    "x": "34",
                    "y": "16"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "14.00 ±0.10 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-cap-height",
                    "data-role": "height-value",
                    "font-size": "2.0",
                    "font-variant-numeric": "tabular-nums",
                    "x": "8",
                    "y": "40"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "10.00 +0.10/−0.00 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-key-pitch",
                    "data-role": "pitch-value",
                    "font-variant-numeric": "tabular-nums",
                    "text-anchor": "middle",
                    "x": "72.1",
                    "y": "6"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "19.05 ±0.05 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "datum-a",
                    "data-role": "datum-label",
                    "text-anchor": "middle",
                    "x": "34",
                    "y": "81"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "A"
                },
                {
                  "attrs": {
                    "data-content-id": "datum-b",
                    "data-role": "datum-label",
                    "x": "38",
                    "y": "81"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "B"
                }
              ],
              "tag": "g"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-cap-width",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "88",
                "y": "28"
              },
              "children": [],
              "tag": "text",
              "text": "Cap section width"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-cap-width",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "88",
                "y": "33"
              },
              "children": [],
              "tag": "text",
              "text": "14.00 ±0.10 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-cap-height",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "134",
                "y": "28"
              },
              "children": [],
              "tag": "text",
              "text": "Selected cap height above datum A"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-cap-height",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "134",
                "y": "33"
              },
              "children": [],
              "tag": "text",
              "text": "10.00 +0.10/−0.00 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-stem-width",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "88",
                "y": "42"
              },
              "children": [],
              "tag": "text",
              "text": "Guided stem width"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-stem-width",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "88",
                "y": "47"
              },
              "children": [],
              "tag": "text",
              "text": "4.00 ±0.10 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-stem-travel",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "134",
                "y": "42"
              },
              "children": [],
              "tag": "text",
              "text": "Stem travel to guided stop"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-stem-travel",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "134",
                "y": "47"
              },
              "children": [],
              "tag": "text",
              "text": "4.00 +0.15/−0.05 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-key-pitch",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "88",
                "y": "56"
              },
              "children": [],
              "tag": "text",
              "text": "Adjacent key centre pitch"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-key-pitch",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "88",
                "y": "61"
              },
              "children": [],
              "tag": "text",
              "text": "19.05 ±0.05 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-shoulder-offset",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "134",
                "y": "56"
              },
              "children": [],
              "tag": "text",
              "text": "Connector shoulder offset from datum B"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-shoulder-offset",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "134",
                "y": "61"
              },
              "children": [],
              "tag": "text",
              "text": "2.75 +0.08/−0.02 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-blade-thickness",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "88",
                "y": "70"
              },
              "children": [],
              "tag": "text",
              "text": "Offset contact blade thickness"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-blade-thickness",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "88",
                "y": "75"
              },
              "children": [],
              "tag": "text",
              "text": "0.30 ±0.02 mm"
            },
            {
              "attrs": {
                "data-content-id": "selected-variant",
                "data-role": "selected-variant",
                "font-size": "3.4",
                "font-weight": "700",
                "x": "6",
                "y": "84"
              },
              "children": [],
              "tag": "text",
              "text": "Extended / 10 mm guided cap"
            },
            {
              "attrs": {
                "data-content-id": "fitting-intent",
                "data-role": "fitting-intent",
                "font-size": "2.4",
                "x": "6",
                "y": "90"
              },
              "children": [],
              "tag": "text",
              "text": "Tall asymmetric shoulder and full travel for the deep bench stop"
            },
            {
              "attrs": {
                "data-content-id": "inspection-note",
                "data-max-width-mm": "62",
                "data-role": "inspection-note",
                "font-size": "2.3",
                "x": "6",
                "y": "97"
              },
              "children": [
                {
                  "attrs": {
                    "dy": "0",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "Clean datum A before comparison. The extended"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "guided shoulder is intentionally asymmetric; do not"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "mirror it to make the drawing appear balanced. These"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "synthetic values support interface verification only"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "and are not toolmaking instructions or a production"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "certification."
                }
              ],
              "tag": "text"
            }
          ],
          "tag": "svg"
        },
        "variant_id": "extended",
        "version": "1.0.0",
        "view_box": "0 0 180 120"
      },
      "low": {
        "datums": [
          {
            "definition": "Lower guided-shoulder seating face",
            "id": "A",
            "role": "mounting-face"
          },
          {
            "definition": "Vertical plane through the cap and stem centres",
            "id": "B",
            "role": "centre-plane"
          }
        ],
        "dimensions": [
          {
            "datum": "B",
            "display": "14.00 ±0.10 mm",
            "id": "cap-width",
            "label": "Cap section width",
            "limits": "13.90…14.10 mm",
            "lower_mm": "13.90",
            "nominal_mm": "14.00",
            "primitive": "cap-section-width",
            "role": "overall-width",
            "symbol": "W",
            "tolerance_id": "general-linear",
            "unit": "mm",
            "upper_mm": "14.10"
          },
          {
            "datum": "A",
            "display": "6.00 +0.10/−0.00 mm",
            "id": "cap-height",
            "label": "Selected cap height above datum A",
            "limits": "6.00…6.10 mm",
            "lower_mm": "6.00",
            "nominal_mm": "6.00",
            "primitive": "cap-section-height",
            "role": "selected-height",
            "symbol": "H",
            "tolerance_id": "guided-height",
            "unit": "mm",
            "upper_mm": "6.10"
          },
          {
            "datum": "B",
            "display": "4.00 ±0.10 mm",
            "id": "stem-width",
            "label": "Guided stem width",
            "limits": "3.90…4.10 mm",
            "lower_mm": "3.90",
            "nominal_mm": "4.00",
            "primitive": "stem-guide",
            "role": "guided-stem-width",
            "symbol": "S",
            "tolerance_id": "general-linear",
            "unit": "mm",
            "upper_mm": "4.10"
          },
          {
            "datum": "A",
            "display": "2.40 +0.15/−0.05 mm",
            "id": "stem-travel",
            "label": "Stem travel to guided stop",
            "limits": "2.35…2.55 mm",
            "lower_mm": "2.35",
            "nominal_mm": "2.40",
            "primitive": "travel-rule",
            "role": "selected-travel",
            "symbol": "T",
            "tolerance_id": "travel-limit",
            "unit": "mm",
            "upper_mm": "2.55"
          },
          {
            "datum": "B",
            "display": "19.05 ±0.05 mm",
            "id": "key-pitch",
            "label": "Adjacent key centre pitch",
            "limits": "19.00…19.10 mm",
            "lower_mm": "19.00",
            "nominal_mm": "19.05",
            "primitive": "pitch-rule",
            "role": "repeated-spacing",
            "symbol": "P",
            "tolerance_id": "pitch-registry",
            "unit": "mm",
            "upper_mm": "19.10"
          },
          {
            "datum": "B",
            "display": "2.75 +0.08/−0.02 mm",
            "id": "shoulder-offset",
            "label": "Connector shoulder offset from datum B",
            "limits": "2.73…2.83 mm",
            "lower_mm": "2.73",
            "nominal_mm": "2.75",
            "primitive": "shoulder-guide",
            "role": "connector-location",
            "symbol": "O",
            "tolerance_id": "shoulder-location",
            "unit": "mm",
            "upper_mm": "2.83"
          },
          {
            "datum": "A",
            "display": "0.30 ±0.02 mm",
            "id": "blade-thickness",
            "label": "Offset contact blade thickness",
            "limits": "0.28…0.32 mm",
            "lower_mm": "0.28",
            "nominal_mm": "0.30",
            "primitive": "contact-blade",
            "role": "contact-thickness",
            "symbol": "B",
            "tolerance_id": "blade-stock",
            "unit": "mm",
            "upper_mm": "0.32"
          }
        ],
        "drawing_scale": "4:1",
        "generator": "helix-product-geometry-spec-core",
        "layout": "geometry-led",
        "notes": {
          "description": "Original synthetic three-variant key module for a bench fitting experiment; not a certified manufacturing drawing.",
          "inspection": "Clean datum A before comparison. The extended guided shoulder is intentionally asymmetric; do not mirror it to make the drawing appear balanced. These synthetic values support interface verification only and are not toolmaking instructions or a production certification.",
          "section": "Section A—A follows the guided shoulder and leaves the offset contact blade visible."
        },
        "part_id": "k3-bench-key-module",
        "physical_scale": "1",
        "physical_sheet_mm": {
          "height": "120",
          "width": "180"
        },
        "projection": "third-angle",
        "selected_variant": {
          "fitting_intent": "Short cap and reduced travel for the low bench stop",
          "id": "low",
          "label": "Low / 6 mm cap"
        },
        "svg": {
          "attrs": {
            "aria-labelledby": "part-title part-desc",
            "data-dimension-precision": "2",
            "data-drawing-scale": "4:1",
            "data-layout": "geometry-led",
            "data-part-id": "k3-bench-key-module",
            "data-units": "mm",
            "data-variant": "low",
            "font-size": "2.4",
            "height": "120mm",
            "role": "img",
            "viewBox": "0 0 180 120",
            "width": "180mm"
          },
          "children": [
            {
              "attrs": {
                "id": "part-title"
              },
              "children": [],
              "tag": "title",
              "text": "K3 bench calibration key module — low"
            },
            {
              "attrs": {
                "id": "part-desc"
              },
              "children": [],
              "tag": "desc",
              "text": "Third-angle section A—A at 4:1. Original synthetic three-variant key module for a bench fitting experiment; not a certified manufacturing drawing."
            },
            {
              "attrs": {
                "data-primitive": "drawing-sheet",
                "data-role": "sheet-boundary",
                "fill": "#ffffff",
                "height": "119",
                "width": "179",
                "x": "0.5",
                "y": "0.5"
              },
              "children": [],
              "tag": "rect"
            },
            {
              "attrs": {
                "data-content-id": "registration",
                "data-role": "drawing-registration",
                "x": "6",
                "y": "10"
              },
              "children": [],
              "tag": "text",
              "text": "K3 / R3 / SECTION A—A / THIRD-ANGLE / 4:1"
            },
            {
              "attrs": {
                "data-layout": "geometry-led",
                "id": "part-section",
                "transform": "translate(12 -2)"
              },
              "children": [
                {
                  "attrs": {
                    "data-dimension-id": "cap-width",
                    "data-height-role": "cap-section-height",
                    "data-primitive": "cap-section-width",
                    "data-role": "selected-cap",
                    "height": "24",
                    "width": "56",
                    "x": "6",
                    "y": "36"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "stem-width",
                    "data-primitive": "stem-guide",
                    "data-role": "guided-stem",
                    "data-travel-role": "travel-rule",
                    "height": "9.6",
                    "width": "16",
                    "x": "26",
                    "y": "60"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "blade-thickness",
                    "data-location-role": "shoulder-guide",
                    "data-primitive": "contact-blade",
                    "data-role": "offset-contact",
                    "height": "9.6",
                    "width": "1.2",
                    "x": "45",
                    "y": "60"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "shoulder-offset",
                    "data-role": "shoulder-offset-dimension",
                    "x1": "34",
                    "x2": "45",
                    "y1": "58",
                    "y2": "58"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "datum-b-centre-plane",
                    "stroke-dasharray": "3 2",
                    "x1": "34",
                    "x2": "34",
                    "y1": "32",
                    "y2": "71.6"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "datum-a-mounting-face",
                    "stroke-width": "0.8",
                    "x1": "6",
                    "x2": "62",
                    "y1": "60",
                    "y2": "60"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "cap-width",
                    "data-role": "width-dimension",
                    "x1": "6",
                    "x2": "62",
                    "y1": "33",
                    "y2": "33"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "width-tick",
                    "x1": "6",
                    "x2": "6",
                    "y1": "32",
                    "y2": "34"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "width-tick",
                    "x1": "62",
                    "x2": "62",
                    "y1": "32",
                    "y2": "34"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "cap-height",
                    "data-role": "height-dimension",
                    "x1": "65",
                    "x2": "65",
                    "y1": "36",
                    "y2": "60"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "stem-travel",
                    "data-role": "travel-dimension",
                    "x1": "45",
                    "x2": "45",
                    "y1": "60",
                    "y2": "69.6"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "key-pitch",
                    "data-role": "pitch-dimension",
                    "x1": "34",
                    "x2": "110.2",
                    "y1": "8",
                    "y2": "8"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "pitch-origin-tick",
                    "x1": "34",
                    "x2": "34",
                    "y1": "6",
                    "y2": "10"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "pitch-next-centre-tick",
                    "x1": "110.2",
                    "x2": "110.2",
                    "y1": "6",
                    "y2": "10"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "adjacent-centre-projection",
                    "stroke-dasharray": "2 2",
                    "x1": "110.2",
                    "x2": "110.2",
                    "y1": "11",
                    "y2": "24"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-cap-width",
                    "data-role": "width-value",
                    "font-variant-numeric": "tabular-nums",
                    "text-anchor": "middle",
                    "x": "34",
                    "y": "32"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "14.00 ±0.10 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-cap-height",
                    "data-role": "height-value",
                    "font-size": "2.0",
                    "font-variant-numeric": "tabular-nums",
                    "x": "8",
                    "y": "48"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "6.00 +0.10/−0.00 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-key-pitch",
                    "data-role": "pitch-value",
                    "font-variant-numeric": "tabular-nums",
                    "text-anchor": "middle",
                    "x": "72.1",
                    "y": "6"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "19.05 ±0.05 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "datum-a",
                    "data-role": "datum-label",
                    "text-anchor": "middle",
                    "x": "34",
                    "y": "74.6"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "A"
                },
                {
                  "attrs": {
                    "data-content-id": "datum-b",
                    "data-role": "datum-label",
                    "x": "38",
                    "y": "74.6"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "B"
                }
              ],
              "tag": "g"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-cap-width",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "88",
                "y": "28"
              },
              "children": [],
              "tag": "text",
              "text": "Cap section width"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-cap-width",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "88",
                "y": "33"
              },
              "children": [],
              "tag": "text",
              "text": "14.00 ±0.10 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-cap-height",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "134",
                "y": "28"
              },
              "children": [],
              "tag": "text",
              "text": "Selected cap height above datum A"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-cap-height",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "134",
                "y": "33"
              },
              "children": [],
              "tag": "text",
              "text": "6.00 +0.10/−0.00 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-stem-width",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "88",
                "y": "42"
              },
              "children": [],
              "tag": "text",
              "text": "Guided stem width"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-stem-width",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "88",
                "y": "47"
              },
              "children": [],
              "tag": "text",
              "text": "4.00 ±0.10 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-stem-travel",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "134",
                "y": "42"
              },
              "children": [],
              "tag": "text",
              "text": "Stem travel to guided stop"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-stem-travel",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "134",
                "y": "47"
              },
              "children": [],
              "tag": "text",
              "text": "2.40 +0.15/−0.05 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-key-pitch",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "88",
                "y": "56"
              },
              "children": [],
              "tag": "text",
              "text": "Adjacent key centre pitch"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-key-pitch",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "88",
                "y": "61"
              },
              "children": [],
              "tag": "text",
              "text": "19.05 ±0.05 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-shoulder-offset",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "134",
                "y": "56"
              },
              "children": [],
              "tag": "text",
              "text": "Connector shoulder offset from datum B"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-shoulder-offset",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "134",
                "y": "61"
              },
              "children": [],
              "tag": "text",
              "text": "2.75 +0.08/−0.02 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-blade-thickness",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "88",
                "y": "70"
              },
              "children": [],
              "tag": "text",
              "text": "Offset contact blade thickness"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-blade-thickness",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "88",
                "y": "75"
              },
              "children": [],
              "tag": "text",
              "text": "0.30 ±0.02 mm"
            },
            {
              "attrs": {
                "data-content-id": "selected-variant",
                "data-role": "selected-variant",
                "font-size": "3.4",
                "font-weight": "700",
                "x": "6",
                "y": "84"
              },
              "children": [],
              "tag": "text",
              "text": "Low / 6 mm cap"
            },
            {
              "attrs": {
                "data-content-id": "fitting-intent",
                "data-role": "fitting-intent",
                "font-size": "2.4",
                "x": "6",
                "y": "90"
              },
              "children": [],
              "tag": "text",
              "text": "Short cap and reduced travel for the low bench stop"
            },
            {
              "attrs": {
                "data-content-id": "inspection-note",
                "data-max-width-mm": "62",
                "data-role": "inspection-note",
                "font-size": "2.3",
                "x": "6",
                "y": "97"
              },
              "children": [
                {
                  "attrs": {
                    "dy": "0",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "Clean datum A before comparison. The extended"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "guided shoulder is intentionally asymmetric; do not"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "mirror it to make the drawing appear balanced. These"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "synthetic values support interface verification only"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "and are not toolmaking instructions or a production"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "certification."
                }
              ],
              "tag": "text"
            }
          ],
          "tag": "svg"
        },
        "variant_id": "low",
        "version": "1.0.0",
        "view_box": "0 0 180 120"
      },
      "standard": {
        "datums": [
          {
            "definition": "Lower guided-shoulder seating face",
            "id": "A",
            "role": "mounting-face"
          },
          {
            "definition": "Vertical plane through the cap and stem centres",
            "id": "B",
            "role": "centre-plane"
          }
        ],
        "dimensions": [
          {
            "datum": "B",
            "display": "14.00 ±0.10 mm",
            "id": "cap-width",
            "label": "Cap section width",
            "limits": "13.90…14.10 mm",
            "lower_mm": "13.90",
            "nominal_mm": "14.00",
            "primitive": "cap-section-width",
            "role": "overall-width",
            "symbol": "W",
            "tolerance_id": "general-linear",
            "unit": "mm",
            "upper_mm": "14.10"
          },
          {
            "datum": "A",
            "display": "8.00 +0.10/−0.00 mm",
            "id": "cap-height",
            "label": "Selected cap height above datum A",
            "limits": "8.00…8.10 mm",
            "lower_mm": "8.00",
            "nominal_mm": "8.00",
            "primitive": "cap-section-height",
            "role": "selected-height",
            "symbol": "H",
            "tolerance_id": "guided-height",
            "unit": "mm",
            "upper_mm": "8.10"
          },
          {
            "datum": "B",
            "display": "4.00 ±0.10 mm",
            "id": "stem-width",
            "label": "Guided stem width",
            "limits": "3.90…4.10 mm",
            "lower_mm": "3.90",
            "nominal_mm": "4.00",
            "primitive": "stem-guide",
            "role": "guided-stem-width",
            "symbol": "S",
            "tolerance_id": "general-linear",
            "unit": "mm",
            "upper_mm": "4.10"
          },
          {
            "datum": "A",
            "display": "3.20 +0.15/−0.05 mm",
            "id": "stem-travel",
            "label": "Stem travel to guided stop",
            "limits": "3.15…3.35 mm",
            "lower_mm": "3.15",
            "nominal_mm": "3.20",
            "primitive": "travel-rule",
            "role": "selected-travel",
            "symbol": "T",
            "tolerance_id": "travel-limit",
            "unit": "mm",
            "upper_mm": "3.35"
          },
          {
            "datum": "B",
            "display": "19.05 ±0.05 mm",
            "id": "key-pitch",
            "label": "Adjacent key centre pitch",
            "limits": "19.00…19.10 mm",
            "lower_mm": "19.00",
            "nominal_mm": "19.05",
            "primitive": "pitch-rule",
            "role": "repeated-spacing",
            "symbol": "P",
            "tolerance_id": "pitch-registry",
            "unit": "mm",
            "upper_mm": "19.10"
          },
          {
            "datum": "B",
            "display": "2.75 +0.08/−0.02 mm",
            "id": "shoulder-offset",
            "label": "Connector shoulder offset from datum B",
            "limits": "2.73…2.83 mm",
            "lower_mm": "2.73",
            "nominal_mm": "2.75",
            "primitive": "shoulder-guide",
            "role": "connector-location",
            "symbol": "O",
            "tolerance_id": "shoulder-location",
            "unit": "mm",
            "upper_mm": "2.83"
          },
          {
            "datum": "A",
            "display": "0.30 ±0.02 mm",
            "id": "blade-thickness",
            "label": "Offset contact blade thickness",
            "limits": "0.28…0.32 mm",
            "lower_mm": "0.28",
            "nominal_mm": "0.30",
            "primitive": "contact-blade",
            "role": "contact-thickness",
            "symbol": "B",
            "tolerance_id": "blade-stock",
            "unit": "mm",
            "upper_mm": "0.32"
          }
        ],
        "drawing_scale": "4:1",
        "generator": "helix-product-geometry-spec-core",
        "layout": "geometry-led",
        "notes": {
          "description": "Original synthetic three-variant key module for a bench fitting experiment; not a certified manufacturing drawing.",
          "inspection": "Clean datum A before comparison. The extended guided shoulder is intentionally asymmetric; do not mirror it to make the drawing appear balanced. These synthetic values support interface verification only and are not toolmaking instructions or a production certification.",
          "section": "Section A—A follows the guided shoulder and leaves the offset contact blade visible."
        },
        "part_id": "k3-bench-key-module",
        "physical_scale": "1",
        "physical_sheet_mm": {
          "height": "120",
          "width": "180"
        },
        "projection": "third-angle",
        "selected_variant": {
          "fitting_intent": "Middle cap and nominal travel for the reference stop",
          "id": "standard",
          "label": "Standard / 8 mm cap"
        },
        "svg": {
          "attrs": {
            "aria-labelledby": "part-title part-desc",
            "data-dimension-precision": "2",
            "data-drawing-scale": "4:1",
            "data-layout": "geometry-led",
            "data-part-id": "k3-bench-key-module",
            "data-units": "mm",
            "data-variant": "standard",
            "font-size": "2.4",
            "height": "120mm",
            "role": "img",
            "viewBox": "0 0 180 120",
            "width": "180mm"
          },
          "children": [
            {
              "attrs": {
                "id": "part-title"
              },
              "children": [],
              "tag": "title",
              "text": "K3 bench calibration key module — standard"
            },
            {
              "attrs": {
                "id": "part-desc"
              },
              "children": [],
              "tag": "desc",
              "text": "Third-angle section A—A at 4:1. Original synthetic three-variant key module for a bench fitting experiment; not a certified manufacturing drawing."
            },
            {
              "attrs": {
                "data-primitive": "drawing-sheet",
                "data-role": "sheet-boundary",
                "fill": "#ffffff",
                "height": "119",
                "width": "179",
                "x": "0.5",
                "y": "0.5"
              },
              "children": [],
              "tag": "rect"
            },
            {
              "attrs": {
                "data-content-id": "registration",
                "data-role": "drawing-registration",
                "x": "6",
                "y": "10"
              },
              "children": [],
              "tag": "text",
              "text": "K3 / R3 / SECTION A—A / THIRD-ANGLE / 4:1"
            },
            {
              "attrs": {
                "data-layout": "geometry-led",
                "id": "part-section",
                "transform": "translate(12 -2)"
              },
              "children": [
                {
                  "attrs": {
                    "data-dimension-id": "cap-width",
                    "data-height-role": "cap-section-height",
                    "data-primitive": "cap-section-width",
                    "data-role": "selected-cap",
                    "height": "32",
                    "width": "56",
                    "x": "6",
                    "y": "28"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "stem-width",
                    "data-primitive": "stem-guide",
                    "data-role": "guided-stem",
                    "data-travel-role": "travel-rule",
                    "height": "12.8",
                    "width": "16",
                    "x": "26",
                    "y": "60"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "blade-thickness",
                    "data-location-role": "shoulder-guide",
                    "data-primitive": "contact-blade",
                    "data-role": "offset-contact",
                    "height": "12.8",
                    "width": "1.2",
                    "x": "45",
                    "y": "60"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "shoulder-offset",
                    "data-role": "shoulder-offset-dimension",
                    "x1": "34",
                    "x2": "45",
                    "y1": "58",
                    "y2": "58"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "datum-b-centre-plane",
                    "stroke-dasharray": "3 2",
                    "x1": "34",
                    "x2": "34",
                    "y1": "24",
                    "y2": "74.8"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "datum-a-mounting-face",
                    "stroke-width": "0.8",
                    "x1": "6",
                    "x2": "62",
                    "y1": "60",
                    "y2": "60"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "cap-width",
                    "data-role": "width-dimension",
                    "x1": "6",
                    "x2": "62",
                    "y1": "25",
                    "y2": "25"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "width-tick",
                    "x1": "6",
                    "x2": "6",
                    "y1": "24",
                    "y2": "26"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "width-tick",
                    "x1": "62",
                    "x2": "62",
                    "y1": "24",
                    "y2": "26"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "cap-height",
                    "data-role": "height-dimension",
                    "x1": "65",
                    "x2": "65",
                    "y1": "28",
                    "y2": "60"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "stem-travel",
                    "data-role": "travel-dimension",
                    "x1": "45",
                    "x2": "45",
                    "y1": "60",
                    "y2": "72.8"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "key-pitch",
                    "data-role": "pitch-dimension",
                    "x1": "34",
                    "x2": "110.2",
                    "y1": "8",
                    "y2": "8"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "pitch-origin-tick",
                    "x1": "34",
                    "x2": "34",
                    "y1": "6",
                    "y2": "10"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "pitch-next-centre-tick",
                    "x1": "110.2",
                    "x2": "110.2",
                    "y1": "6",
                    "y2": "10"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "adjacent-centre-projection",
                    "stroke-dasharray": "2 2",
                    "x1": "110.2",
                    "x2": "110.2",
                    "y1": "11",
                    "y2": "24"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-cap-width",
                    "data-role": "width-value",
                    "font-variant-numeric": "tabular-nums",
                    "text-anchor": "middle",
                    "x": "34",
                    "y": "24"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "14.00 ±0.10 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-cap-height",
                    "data-role": "height-value",
                    "font-size": "2.0",
                    "font-variant-numeric": "tabular-nums",
                    "x": "8",
                    "y": "44"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "8.00 +0.10/−0.00 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-key-pitch",
                    "data-role": "pitch-value",
                    "font-variant-numeric": "tabular-nums",
                    "text-anchor": "middle",
                    "x": "72.1",
                    "y": "6"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "19.05 ±0.05 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "datum-a",
                    "data-role": "datum-label",
                    "text-anchor": "middle",
                    "x": "34",
                    "y": "77.8"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "A"
                },
                {
                  "attrs": {
                    "data-content-id": "datum-b",
                    "data-role": "datum-label",
                    "x": "38",
                    "y": "77.8"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "B"
                }
              ],
              "tag": "g"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-cap-width",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "88",
                "y": "28"
              },
              "children": [],
              "tag": "text",
              "text": "Cap section width"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-cap-width",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "88",
                "y": "33"
              },
              "children": [],
              "tag": "text",
              "text": "14.00 ±0.10 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-cap-height",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "134",
                "y": "28"
              },
              "children": [],
              "tag": "text",
              "text": "Selected cap height above datum A"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-cap-height",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "134",
                "y": "33"
              },
              "children": [],
              "tag": "text",
              "text": "8.00 +0.10/−0.00 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-stem-width",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "88",
                "y": "42"
              },
              "children": [],
              "tag": "text",
              "text": "Guided stem width"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-stem-width",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "88",
                "y": "47"
              },
              "children": [],
              "tag": "text",
              "text": "4.00 ±0.10 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-stem-travel",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "134",
                "y": "42"
              },
              "children": [],
              "tag": "text",
              "text": "Stem travel to guided stop"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-stem-travel",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "134",
                "y": "47"
              },
              "children": [],
              "tag": "text",
              "text": "3.20 +0.15/−0.05 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-key-pitch",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "88",
                "y": "56"
              },
              "children": [],
              "tag": "text",
              "text": "Adjacent key centre pitch"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-key-pitch",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "88",
                "y": "61"
              },
              "children": [],
              "tag": "text",
              "text": "19.05 ±0.05 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-shoulder-offset",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "134",
                "y": "56"
              },
              "children": [],
              "tag": "text",
              "text": "Connector shoulder offset from datum B"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-shoulder-offset",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "134",
                "y": "61"
              },
              "children": [],
              "tag": "text",
              "text": "2.75 +0.08/−0.02 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-blade-thickness",
                "data-max-width-mm": "42",
                "data-role": "spec-label",
                "font-size": "1.9",
                "x": "88",
                "y": "70"
              },
              "children": [],
              "tag": "text",
              "text": "Offset contact blade thickness"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-blade-thickness",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.2",
                "font-variant-numeric": "tabular-nums",
                "x": "88",
                "y": "75"
              },
              "children": [],
              "tag": "text",
              "text": "0.30 ±0.02 mm"
            },
            {
              "attrs": {
                "data-content-id": "selected-variant",
                "data-role": "selected-variant",
                "font-size": "3.4",
                "font-weight": "700",
                "x": "6",
                "y": "84"
              },
              "children": [],
              "tag": "text",
              "text": "Standard / 8 mm cap"
            },
            {
              "attrs": {
                "data-content-id": "fitting-intent",
                "data-role": "fitting-intent",
                "font-size": "2.4",
                "x": "6",
                "y": "90"
              },
              "children": [],
              "tag": "text",
              "text": "Middle cap and nominal travel for the reference stop"
            },
            {
              "attrs": {
                "data-content-id": "inspection-note",
                "data-max-width-mm": "62",
                "data-role": "inspection-note",
                "font-size": "2.3",
                "x": "6",
                "y": "97"
              },
              "children": [
                {
                  "attrs": {
                    "dy": "0",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "Clean datum A before comparison. The extended"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "guided shoulder is intentionally asymmetric; do not"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "mirror it to make the drawing appear balanced. These"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "synthetic values support interface verification only"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "and are not toolmaking instructions or a production"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "certification."
                }
              ],
              "tag": "text"
            }
          ],
          "tag": "svg"
        },
        "variant_id": "standard",
        "version": "1.0.0",
        "view_box": "0 0 180 120"
      }
    },
    "spec-led": {
      "extended": {
        "datums": [
          {
            "definition": "Lower guided-shoulder seating face",
            "id": "A",
            "role": "mounting-face"
          },
          {
            "definition": "Vertical plane through the cap and stem centres",
            "id": "B",
            "role": "centre-plane"
          }
        ],
        "dimensions": [
          {
            "datum": "B",
            "display": "14.00 ±0.10 mm",
            "id": "cap-width",
            "label": "Cap section width",
            "limits": "13.90…14.10 mm",
            "lower_mm": "13.90",
            "nominal_mm": "14.00",
            "primitive": "cap-section-width",
            "role": "overall-width",
            "symbol": "W",
            "tolerance_id": "general-linear",
            "unit": "mm",
            "upper_mm": "14.10"
          },
          {
            "datum": "A",
            "display": "10.00 +0.10/−0.00 mm",
            "id": "cap-height",
            "label": "Selected cap height above datum A",
            "limits": "10.00…10.10 mm",
            "lower_mm": "10.00",
            "nominal_mm": "10.00",
            "primitive": "cap-section-height",
            "role": "selected-height",
            "symbol": "H",
            "tolerance_id": "guided-height",
            "unit": "mm",
            "upper_mm": "10.10"
          },
          {
            "datum": "B",
            "display": "4.00 ±0.10 mm",
            "id": "stem-width",
            "label": "Guided stem width",
            "limits": "3.90…4.10 mm",
            "lower_mm": "3.90",
            "nominal_mm": "4.00",
            "primitive": "stem-guide",
            "role": "guided-stem-width",
            "symbol": "S",
            "tolerance_id": "general-linear",
            "unit": "mm",
            "upper_mm": "4.10"
          },
          {
            "datum": "A",
            "display": "4.00 +0.15/−0.05 mm",
            "id": "stem-travel",
            "label": "Stem travel to guided stop",
            "limits": "3.95…4.15 mm",
            "lower_mm": "3.95",
            "nominal_mm": "4.00",
            "primitive": "travel-rule",
            "role": "selected-travel",
            "symbol": "T",
            "tolerance_id": "travel-limit",
            "unit": "mm",
            "upper_mm": "4.15"
          },
          {
            "datum": "B",
            "display": "19.05 ±0.05 mm",
            "id": "key-pitch",
            "label": "Adjacent key centre pitch",
            "limits": "19.00…19.10 mm",
            "lower_mm": "19.00",
            "nominal_mm": "19.05",
            "primitive": "pitch-rule",
            "role": "repeated-spacing",
            "symbol": "P",
            "tolerance_id": "pitch-registry",
            "unit": "mm",
            "upper_mm": "19.10"
          },
          {
            "datum": "B",
            "display": "2.75 +0.08/−0.02 mm",
            "id": "shoulder-offset",
            "label": "Connector shoulder offset from datum B",
            "limits": "2.73…2.83 mm",
            "lower_mm": "2.73",
            "nominal_mm": "2.75",
            "primitive": "shoulder-guide",
            "role": "connector-location",
            "symbol": "O",
            "tolerance_id": "shoulder-location",
            "unit": "mm",
            "upper_mm": "2.83"
          },
          {
            "datum": "A",
            "display": "0.30 ±0.02 mm",
            "id": "blade-thickness",
            "label": "Offset contact blade thickness",
            "limits": "0.28…0.32 mm",
            "lower_mm": "0.28",
            "nominal_mm": "0.30",
            "primitive": "contact-blade",
            "role": "contact-thickness",
            "symbol": "B",
            "tolerance_id": "blade-stock",
            "unit": "mm",
            "upper_mm": "0.32"
          }
        ],
        "drawing_scale": "4:1",
        "generator": "helix-product-geometry-spec-core",
        "layout": "spec-led",
        "notes": {
          "description": "Original synthetic three-variant key module for a bench fitting experiment; not a certified manufacturing drawing.",
          "inspection": "Clean datum A before comparison. The extended guided shoulder is intentionally asymmetric; do not mirror it to make the drawing appear balanced. These synthetic values support interface verification only and are not toolmaking instructions or a production certification.",
          "section": "Section A—A follows the guided shoulder and leaves the offset contact blade visible."
        },
        "part_id": "k3-bench-key-module",
        "physical_scale": "1",
        "physical_sheet_mm": {
          "height": "120",
          "width": "180"
        },
        "projection": "third-angle",
        "selected_variant": {
          "fitting_intent": "Tall asymmetric shoulder and full travel for the deep bench stop",
          "id": "extended",
          "label": "Extended / 10 mm guided cap"
        },
        "svg": {
          "attrs": {
            "aria-labelledby": "part-title part-desc",
            "data-dimension-precision": "2",
            "data-drawing-scale": "4:1",
            "data-layout": "spec-led",
            "data-part-id": "k3-bench-key-module",
            "data-units": "mm",
            "data-variant": "extended",
            "font-size": "2.4",
            "height": "120mm",
            "role": "img",
            "viewBox": "0 0 180 120",
            "width": "180mm"
          },
          "children": [
            {
              "attrs": {
                "id": "part-title"
              },
              "children": [],
              "tag": "title",
              "text": "K3 bench calibration key module — extended"
            },
            {
              "attrs": {
                "id": "part-desc"
              },
              "children": [],
              "tag": "desc",
              "text": "Third-angle section A—A at 4:1. Original synthetic three-variant key module for a bench fitting experiment; not a certified manufacturing drawing."
            },
            {
              "attrs": {
                "data-primitive": "drawing-sheet",
                "data-role": "sheet-boundary",
                "fill": "#ffffff",
                "height": "119",
                "width": "179",
                "x": "0.5",
                "y": "0.5"
              },
              "children": [],
              "tag": "rect"
            },
            {
              "attrs": {
                "data-content-id": "registration",
                "data-role": "drawing-registration",
                "x": "6",
                "y": "10"
              },
              "children": [],
              "tag": "text",
              "text": "K3 / R3 / SECTION A—A / THIRD-ANGLE / 4:1"
            },
            {
              "attrs": {
                "data-layout": "spec-led",
                "id": "part-section",
                "transform": "translate(0 0)"
              },
              "children": [
                {
                  "attrs": {
                    "data-dimension-id": "cap-width",
                    "data-height-role": "cap-section-height",
                    "data-primitive": "cap-section-width",
                    "data-role": "selected-cap",
                    "height": "40",
                    "width": "56",
                    "x": "6",
                    "y": "20"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "stem-width",
                    "data-primitive": "stem-guide",
                    "data-role": "guided-stem",
                    "data-travel-role": "travel-rule",
                    "height": "16",
                    "width": "16",
                    "x": "26",
                    "y": "60"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "blade-thickness",
                    "data-location-role": "shoulder-guide",
                    "data-primitive": "contact-blade",
                    "data-role": "offset-contact",
                    "height": "16",
                    "width": "1.2",
                    "x": "45",
                    "y": "60"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "shoulder-offset",
                    "data-role": "shoulder-offset-dimension",
                    "x1": "34",
                    "x2": "45",
                    "y1": "58",
                    "y2": "58"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "datum-b-centre-plane",
                    "stroke-dasharray": "3 2",
                    "x1": "34",
                    "x2": "34",
                    "y1": "16",
                    "y2": "78"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "datum-a-mounting-face",
                    "stroke-width": "0.8",
                    "x1": "6",
                    "x2": "62",
                    "y1": "60",
                    "y2": "60"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "cap-width",
                    "data-role": "width-dimension",
                    "x1": "6",
                    "x2": "62",
                    "y1": "17",
                    "y2": "17"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "width-tick",
                    "x1": "6",
                    "x2": "6",
                    "y1": "16",
                    "y2": "18"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "width-tick",
                    "x1": "62",
                    "x2": "62",
                    "y1": "16",
                    "y2": "18"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "cap-height",
                    "data-role": "height-dimension",
                    "x1": "65",
                    "x2": "65",
                    "y1": "20",
                    "y2": "60"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "stem-travel",
                    "data-role": "travel-dimension",
                    "x1": "45",
                    "x2": "45",
                    "y1": "60",
                    "y2": "76"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "key-pitch",
                    "data-role": "pitch-dimension",
                    "x1": "34",
                    "x2": "110.2",
                    "y1": "8",
                    "y2": "8"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "pitch-origin-tick",
                    "x1": "34",
                    "x2": "34",
                    "y1": "6",
                    "y2": "10"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "pitch-next-centre-tick",
                    "x1": "110.2",
                    "x2": "110.2",
                    "y1": "6",
                    "y2": "10"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "adjacent-centre-projection",
                    "stroke-dasharray": "2 2",
                    "x1": "110.2",
                    "x2": "110.2",
                    "y1": "11",
                    "y2": "24"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-cap-width",
                    "data-role": "width-value",
                    "font-variant-numeric": "tabular-nums",
                    "text-anchor": "middle",
                    "x": "34",
                    "y": "16"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "14.00 ±0.10 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-cap-height",
                    "data-role": "height-value",
                    "font-size": "2.0",
                    "font-variant-numeric": "tabular-nums",
                    "x": "8",
                    "y": "40"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "10.00 +0.10/−0.00 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-key-pitch",
                    "data-role": "pitch-value",
                    "font-variant-numeric": "tabular-nums",
                    "text-anchor": "middle",
                    "x": "72.1",
                    "y": "6"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "19.05 ±0.05 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "datum-a",
                    "data-role": "datum-label",
                    "text-anchor": "middle",
                    "x": "34",
                    "y": "81"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "A"
                },
                {
                  "attrs": {
                    "data-content-id": "datum-b",
                    "data-role": "datum-label",
                    "x": "38",
                    "y": "81"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "B"
                }
              ],
              "tag": "g"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-cap-width",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "18"
              },
              "children": [],
              "tag": "text",
              "text": "Cap section width"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-cap-width",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "21"
              },
              "children": [],
              "tag": "text",
              "text": "14.00 ±0.10 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-cap-height",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "26"
              },
              "children": [],
              "tag": "text",
              "text": "Selected cap height above datum A"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-cap-height",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "29"
              },
              "children": [],
              "tag": "text",
              "text": "10.00 +0.10/−0.00 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-stem-width",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "34"
              },
              "children": [],
              "tag": "text",
              "text": "Guided stem width"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-stem-width",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "37"
              },
              "children": [],
              "tag": "text",
              "text": "4.00 ±0.10 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-stem-travel",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "42"
              },
              "children": [],
              "tag": "text",
              "text": "Stem travel to guided stop"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-stem-travel",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "45"
              },
              "children": [],
              "tag": "text",
              "text": "4.00 +0.15/−0.05 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-key-pitch",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "50"
              },
              "children": [],
              "tag": "text",
              "text": "Adjacent key centre pitch"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-key-pitch",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "53"
              },
              "children": [],
              "tag": "text",
              "text": "19.05 ±0.05 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-shoulder-offset",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "58"
              },
              "children": [],
              "tag": "text",
              "text": "Connector shoulder offset from datum B"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-shoulder-offset",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "61"
              },
              "children": [],
              "tag": "text",
              "text": "2.75 +0.08/−0.02 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-blade-thickness",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "66"
              },
              "children": [],
              "tag": "text",
              "text": "Offset contact blade thickness"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-blade-thickness",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "69"
              },
              "children": [],
              "tag": "text",
              "text": "0.30 ±0.02 mm"
            },
            {
              "attrs": {
                "data-content-id": "selected-variant",
                "data-role": "selected-variant",
                "font-size": "3.4",
                "font-weight": "700",
                "x": "6",
                "y": "84"
              },
              "children": [],
              "tag": "text",
              "text": "Extended / 10 mm guided cap"
            },
            {
              "attrs": {
                "data-content-id": "fitting-intent",
                "data-role": "fitting-intent",
                "font-size": "2.4",
                "x": "6",
                "y": "90"
              },
              "children": [],
              "tag": "text",
              "text": "Tall asymmetric shoulder and full travel for the deep bench stop"
            },
            {
              "attrs": {
                "data-content-id": "inspection-note",
                "data-max-width-mm": "62",
                "data-role": "inspection-note",
                "font-size": "2.3",
                "x": "6",
                "y": "97"
              },
              "children": [
                {
                  "attrs": {
                    "dy": "0",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "Clean datum A before comparison. The extended"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "guided shoulder is intentionally asymmetric; do not"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "mirror it to make the drawing appear balanced. These"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "synthetic values support interface verification only"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "and are not toolmaking instructions or a production"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "certification."
                }
              ],
              "tag": "text"
            }
          ],
          "tag": "svg"
        },
        "variant_id": "extended",
        "version": "1.0.0",
        "view_box": "0 0 180 120"
      },
      "low": {
        "datums": [
          {
            "definition": "Lower guided-shoulder seating face",
            "id": "A",
            "role": "mounting-face"
          },
          {
            "definition": "Vertical plane through the cap and stem centres",
            "id": "B",
            "role": "centre-plane"
          }
        ],
        "dimensions": [
          {
            "datum": "B",
            "display": "14.00 ±0.10 mm",
            "id": "cap-width",
            "label": "Cap section width",
            "limits": "13.90…14.10 mm",
            "lower_mm": "13.90",
            "nominal_mm": "14.00",
            "primitive": "cap-section-width",
            "role": "overall-width",
            "symbol": "W",
            "tolerance_id": "general-linear",
            "unit": "mm",
            "upper_mm": "14.10"
          },
          {
            "datum": "A",
            "display": "6.00 +0.10/−0.00 mm",
            "id": "cap-height",
            "label": "Selected cap height above datum A",
            "limits": "6.00…6.10 mm",
            "lower_mm": "6.00",
            "nominal_mm": "6.00",
            "primitive": "cap-section-height",
            "role": "selected-height",
            "symbol": "H",
            "tolerance_id": "guided-height",
            "unit": "mm",
            "upper_mm": "6.10"
          },
          {
            "datum": "B",
            "display": "4.00 ±0.10 mm",
            "id": "stem-width",
            "label": "Guided stem width",
            "limits": "3.90…4.10 mm",
            "lower_mm": "3.90",
            "nominal_mm": "4.00",
            "primitive": "stem-guide",
            "role": "guided-stem-width",
            "symbol": "S",
            "tolerance_id": "general-linear",
            "unit": "mm",
            "upper_mm": "4.10"
          },
          {
            "datum": "A",
            "display": "2.40 +0.15/−0.05 mm",
            "id": "stem-travel",
            "label": "Stem travel to guided stop",
            "limits": "2.35…2.55 mm",
            "lower_mm": "2.35",
            "nominal_mm": "2.40",
            "primitive": "travel-rule",
            "role": "selected-travel",
            "symbol": "T",
            "tolerance_id": "travel-limit",
            "unit": "mm",
            "upper_mm": "2.55"
          },
          {
            "datum": "B",
            "display": "19.05 ±0.05 mm",
            "id": "key-pitch",
            "label": "Adjacent key centre pitch",
            "limits": "19.00…19.10 mm",
            "lower_mm": "19.00",
            "nominal_mm": "19.05",
            "primitive": "pitch-rule",
            "role": "repeated-spacing",
            "symbol": "P",
            "tolerance_id": "pitch-registry",
            "unit": "mm",
            "upper_mm": "19.10"
          },
          {
            "datum": "B",
            "display": "2.75 +0.08/−0.02 mm",
            "id": "shoulder-offset",
            "label": "Connector shoulder offset from datum B",
            "limits": "2.73…2.83 mm",
            "lower_mm": "2.73",
            "nominal_mm": "2.75",
            "primitive": "shoulder-guide",
            "role": "connector-location",
            "symbol": "O",
            "tolerance_id": "shoulder-location",
            "unit": "mm",
            "upper_mm": "2.83"
          },
          {
            "datum": "A",
            "display": "0.30 ±0.02 mm",
            "id": "blade-thickness",
            "label": "Offset contact blade thickness",
            "limits": "0.28…0.32 mm",
            "lower_mm": "0.28",
            "nominal_mm": "0.30",
            "primitive": "contact-blade",
            "role": "contact-thickness",
            "symbol": "B",
            "tolerance_id": "blade-stock",
            "unit": "mm",
            "upper_mm": "0.32"
          }
        ],
        "drawing_scale": "4:1",
        "generator": "helix-product-geometry-spec-core",
        "layout": "spec-led",
        "notes": {
          "description": "Original synthetic three-variant key module for a bench fitting experiment; not a certified manufacturing drawing.",
          "inspection": "Clean datum A before comparison. The extended guided shoulder is intentionally asymmetric; do not mirror it to make the drawing appear balanced. These synthetic values support interface verification only and are not toolmaking instructions or a production certification.",
          "section": "Section A—A follows the guided shoulder and leaves the offset contact blade visible."
        },
        "part_id": "k3-bench-key-module",
        "physical_scale": "1",
        "physical_sheet_mm": {
          "height": "120",
          "width": "180"
        },
        "projection": "third-angle",
        "selected_variant": {
          "fitting_intent": "Short cap and reduced travel for the low bench stop",
          "id": "low",
          "label": "Low / 6 mm cap"
        },
        "svg": {
          "attrs": {
            "aria-labelledby": "part-title part-desc",
            "data-dimension-precision": "2",
            "data-drawing-scale": "4:1",
            "data-layout": "spec-led",
            "data-part-id": "k3-bench-key-module",
            "data-units": "mm",
            "data-variant": "low",
            "font-size": "2.4",
            "height": "120mm",
            "role": "img",
            "viewBox": "0 0 180 120",
            "width": "180mm"
          },
          "children": [
            {
              "attrs": {
                "id": "part-title"
              },
              "children": [],
              "tag": "title",
              "text": "K3 bench calibration key module — low"
            },
            {
              "attrs": {
                "id": "part-desc"
              },
              "children": [],
              "tag": "desc",
              "text": "Third-angle section A—A at 4:1. Original synthetic three-variant key module for a bench fitting experiment; not a certified manufacturing drawing."
            },
            {
              "attrs": {
                "data-primitive": "drawing-sheet",
                "data-role": "sheet-boundary",
                "fill": "#ffffff",
                "height": "119",
                "width": "179",
                "x": "0.5",
                "y": "0.5"
              },
              "children": [],
              "tag": "rect"
            },
            {
              "attrs": {
                "data-content-id": "registration",
                "data-role": "drawing-registration",
                "x": "6",
                "y": "10"
              },
              "children": [],
              "tag": "text",
              "text": "K3 / R3 / SECTION A—A / THIRD-ANGLE / 4:1"
            },
            {
              "attrs": {
                "data-layout": "spec-led",
                "id": "part-section",
                "transform": "translate(0 0)"
              },
              "children": [
                {
                  "attrs": {
                    "data-dimension-id": "cap-width",
                    "data-height-role": "cap-section-height",
                    "data-primitive": "cap-section-width",
                    "data-role": "selected-cap",
                    "height": "24",
                    "width": "56",
                    "x": "6",
                    "y": "36"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "stem-width",
                    "data-primitive": "stem-guide",
                    "data-role": "guided-stem",
                    "data-travel-role": "travel-rule",
                    "height": "9.6",
                    "width": "16",
                    "x": "26",
                    "y": "60"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "blade-thickness",
                    "data-location-role": "shoulder-guide",
                    "data-primitive": "contact-blade",
                    "data-role": "offset-contact",
                    "height": "9.6",
                    "width": "1.2",
                    "x": "45",
                    "y": "60"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "shoulder-offset",
                    "data-role": "shoulder-offset-dimension",
                    "x1": "34",
                    "x2": "45",
                    "y1": "58",
                    "y2": "58"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "datum-b-centre-plane",
                    "stroke-dasharray": "3 2",
                    "x1": "34",
                    "x2": "34",
                    "y1": "32",
                    "y2": "71.6"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "datum-a-mounting-face",
                    "stroke-width": "0.8",
                    "x1": "6",
                    "x2": "62",
                    "y1": "60",
                    "y2": "60"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "cap-width",
                    "data-role": "width-dimension",
                    "x1": "6",
                    "x2": "62",
                    "y1": "33",
                    "y2": "33"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "width-tick",
                    "x1": "6",
                    "x2": "6",
                    "y1": "32",
                    "y2": "34"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "width-tick",
                    "x1": "62",
                    "x2": "62",
                    "y1": "32",
                    "y2": "34"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "cap-height",
                    "data-role": "height-dimension",
                    "x1": "65",
                    "x2": "65",
                    "y1": "36",
                    "y2": "60"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "stem-travel",
                    "data-role": "travel-dimension",
                    "x1": "45",
                    "x2": "45",
                    "y1": "60",
                    "y2": "69.6"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "key-pitch",
                    "data-role": "pitch-dimension",
                    "x1": "34",
                    "x2": "110.2",
                    "y1": "8",
                    "y2": "8"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "pitch-origin-tick",
                    "x1": "34",
                    "x2": "34",
                    "y1": "6",
                    "y2": "10"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "pitch-next-centre-tick",
                    "x1": "110.2",
                    "x2": "110.2",
                    "y1": "6",
                    "y2": "10"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "adjacent-centre-projection",
                    "stroke-dasharray": "2 2",
                    "x1": "110.2",
                    "x2": "110.2",
                    "y1": "11",
                    "y2": "24"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-cap-width",
                    "data-role": "width-value",
                    "font-variant-numeric": "tabular-nums",
                    "text-anchor": "middle",
                    "x": "34",
                    "y": "32"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "14.00 ±0.10 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-cap-height",
                    "data-role": "height-value",
                    "font-size": "2.0",
                    "font-variant-numeric": "tabular-nums",
                    "x": "8",
                    "y": "48"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "6.00 +0.10/−0.00 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-key-pitch",
                    "data-role": "pitch-value",
                    "font-variant-numeric": "tabular-nums",
                    "text-anchor": "middle",
                    "x": "72.1",
                    "y": "6"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "19.05 ±0.05 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "datum-a",
                    "data-role": "datum-label",
                    "text-anchor": "middle",
                    "x": "34",
                    "y": "74.6"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "A"
                },
                {
                  "attrs": {
                    "data-content-id": "datum-b",
                    "data-role": "datum-label",
                    "x": "38",
                    "y": "74.6"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "B"
                }
              ],
              "tag": "g"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-cap-width",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "18"
              },
              "children": [],
              "tag": "text",
              "text": "Cap section width"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-cap-width",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "21"
              },
              "children": [],
              "tag": "text",
              "text": "14.00 ±0.10 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-cap-height",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "26"
              },
              "children": [],
              "tag": "text",
              "text": "Selected cap height above datum A"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-cap-height",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "29"
              },
              "children": [],
              "tag": "text",
              "text": "6.00 +0.10/−0.00 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-stem-width",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "34"
              },
              "children": [],
              "tag": "text",
              "text": "Guided stem width"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-stem-width",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "37"
              },
              "children": [],
              "tag": "text",
              "text": "4.00 ±0.10 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-stem-travel",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "42"
              },
              "children": [],
              "tag": "text",
              "text": "Stem travel to guided stop"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-stem-travel",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "45"
              },
              "children": [],
              "tag": "text",
              "text": "2.40 +0.15/−0.05 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-key-pitch",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "50"
              },
              "children": [],
              "tag": "text",
              "text": "Adjacent key centre pitch"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-key-pitch",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "53"
              },
              "children": [],
              "tag": "text",
              "text": "19.05 ±0.05 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-shoulder-offset",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "58"
              },
              "children": [],
              "tag": "text",
              "text": "Connector shoulder offset from datum B"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-shoulder-offset",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "61"
              },
              "children": [],
              "tag": "text",
              "text": "2.75 +0.08/−0.02 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-blade-thickness",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "66"
              },
              "children": [],
              "tag": "text",
              "text": "Offset contact blade thickness"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-blade-thickness",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "69"
              },
              "children": [],
              "tag": "text",
              "text": "0.30 ±0.02 mm"
            },
            {
              "attrs": {
                "data-content-id": "selected-variant",
                "data-role": "selected-variant",
                "font-size": "3.4",
                "font-weight": "700",
                "x": "6",
                "y": "84"
              },
              "children": [],
              "tag": "text",
              "text": "Low / 6 mm cap"
            },
            {
              "attrs": {
                "data-content-id": "fitting-intent",
                "data-role": "fitting-intent",
                "font-size": "2.4",
                "x": "6",
                "y": "90"
              },
              "children": [],
              "tag": "text",
              "text": "Short cap and reduced travel for the low bench stop"
            },
            {
              "attrs": {
                "data-content-id": "inspection-note",
                "data-max-width-mm": "62",
                "data-role": "inspection-note",
                "font-size": "2.3",
                "x": "6",
                "y": "97"
              },
              "children": [
                {
                  "attrs": {
                    "dy": "0",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "Clean datum A before comparison. The extended"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "guided shoulder is intentionally asymmetric; do not"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "mirror it to make the drawing appear balanced. These"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "synthetic values support interface verification only"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "and are not toolmaking instructions or a production"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "certification."
                }
              ],
              "tag": "text"
            }
          ],
          "tag": "svg"
        },
        "variant_id": "low",
        "version": "1.0.0",
        "view_box": "0 0 180 120"
      },
      "standard": {
        "datums": [
          {
            "definition": "Lower guided-shoulder seating face",
            "id": "A",
            "role": "mounting-face"
          },
          {
            "definition": "Vertical plane through the cap and stem centres",
            "id": "B",
            "role": "centre-plane"
          }
        ],
        "dimensions": [
          {
            "datum": "B",
            "display": "14.00 ±0.10 mm",
            "id": "cap-width",
            "label": "Cap section width",
            "limits": "13.90…14.10 mm",
            "lower_mm": "13.90",
            "nominal_mm": "14.00",
            "primitive": "cap-section-width",
            "role": "overall-width",
            "symbol": "W",
            "tolerance_id": "general-linear",
            "unit": "mm",
            "upper_mm": "14.10"
          },
          {
            "datum": "A",
            "display": "8.00 +0.10/−0.00 mm",
            "id": "cap-height",
            "label": "Selected cap height above datum A",
            "limits": "8.00…8.10 mm",
            "lower_mm": "8.00",
            "nominal_mm": "8.00",
            "primitive": "cap-section-height",
            "role": "selected-height",
            "symbol": "H",
            "tolerance_id": "guided-height",
            "unit": "mm",
            "upper_mm": "8.10"
          },
          {
            "datum": "B",
            "display": "4.00 ±0.10 mm",
            "id": "stem-width",
            "label": "Guided stem width",
            "limits": "3.90…4.10 mm",
            "lower_mm": "3.90",
            "nominal_mm": "4.00",
            "primitive": "stem-guide",
            "role": "guided-stem-width",
            "symbol": "S",
            "tolerance_id": "general-linear",
            "unit": "mm",
            "upper_mm": "4.10"
          },
          {
            "datum": "A",
            "display": "3.20 +0.15/−0.05 mm",
            "id": "stem-travel",
            "label": "Stem travel to guided stop",
            "limits": "3.15…3.35 mm",
            "lower_mm": "3.15",
            "nominal_mm": "3.20",
            "primitive": "travel-rule",
            "role": "selected-travel",
            "symbol": "T",
            "tolerance_id": "travel-limit",
            "unit": "mm",
            "upper_mm": "3.35"
          },
          {
            "datum": "B",
            "display": "19.05 ±0.05 mm",
            "id": "key-pitch",
            "label": "Adjacent key centre pitch",
            "limits": "19.00…19.10 mm",
            "lower_mm": "19.00",
            "nominal_mm": "19.05",
            "primitive": "pitch-rule",
            "role": "repeated-spacing",
            "symbol": "P",
            "tolerance_id": "pitch-registry",
            "unit": "mm",
            "upper_mm": "19.10"
          },
          {
            "datum": "B",
            "display": "2.75 +0.08/−0.02 mm",
            "id": "shoulder-offset",
            "label": "Connector shoulder offset from datum B",
            "limits": "2.73…2.83 mm",
            "lower_mm": "2.73",
            "nominal_mm": "2.75",
            "primitive": "shoulder-guide",
            "role": "connector-location",
            "symbol": "O",
            "tolerance_id": "shoulder-location",
            "unit": "mm",
            "upper_mm": "2.83"
          },
          {
            "datum": "A",
            "display": "0.30 ±0.02 mm",
            "id": "blade-thickness",
            "label": "Offset contact blade thickness",
            "limits": "0.28…0.32 mm",
            "lower_mm": "0.28",
            "nominal_mm": "0.30",
            "primitive": "contact-blade",
            "role": "contact-thickness",
            "symbol": "B",
            "tolerance_id": "blade-stock",
            "unit": "mm",
            "upper_mm": "0.32"
          }
        ],
        "drawing_scale": "4:1",
        "generator": "helix-product-geometry-spec-core",
        "layout": "spec-led",
        "notes": {
          "description": "Original synthetic three-variant key module for a bench fitting experiment; not a certified manufacturing drawing.",
          "inspection": "Clean datum A before comparison. The extended guided shoulder is intentionally asymmetric; do not mirror it to make the drawing appear balanced. These synthetic values support interface verification only and are not toolmaking instructions or a production certification.",
          "section": "Section A—A follows the guided shoulder and leaves the offset contact blade visible."
        },
        "part_id": "k3-bench-key-module",
        "physical_scale": "1",
        "physical_sheet_mm": {
          "height": "120",
          "width": "180"
        },
        "projection": "third-angle",
        "selected_variant": {
          "fitting_intent": "Middle cap and nominal travel for the reference stop",
          "id": "standard",
          "label": "Standard / 8 mm cap"
        },
        "svg": {
          "attrs": {
            "aria-labelledby": "part-title part-desc",
            "data-dimension-precision": "2",
            "data-drawing-scale": "4:1",
            "data-layout": "spec-led",
            "data-part-id": "k3-bench-key-module",
            "data-units": "mm",
            "data-variant": "standard",
            "font-size": "2.4",
            "height": "120mm",
            "role": "img",
            "viewBox": "0 0 180 120",
            "width": "180mm"
          },
          "children": [
            {
              "attrs": {
                "id": "part-title"
              },
              "children": [],
              "tag": "title",
              "text": "K3 bench calibration key module — standard"
            },
            {
              "attrs": {
                "id": "part-desc"
              },
              "children": [],
              "tag": "desc",
              "text": "Third-angle section A—A at 4:1. Original synthetic three-variant key module for a bench fitting experiment; not a certified manufacturing drawing."
            },
            {
              "attrs": {
                "data-primitive": "drawing-sheet",
                "data-role": "sheet-boundary",
                "fill": "#ffffff",
                "height": "119",
                "width": "179",
                "x": "0.5",
                "y": "0.5"
              },
              "children": [],
              "tag": "rect"
            },
            {
              "attrs": {
                "data-content-id": "registration",
                "data-role": "drawing-registration",
                "x": "6",
                "y": "10"
              },
              "children": [],
              "tag": "text",
              "text": "K3 / R3 / SECTION A—A / THIRD-ANGLE / 4:1"
            },
            {
              "attrs": {
                "data-layout": "spec-led",
                "id": "part-section",
                "transform": "translate(0 0)"
              },
              "children": [
                {
                  "attrs": {
                    "data-dimension-id": "cap-width",
                    "data-height-role": "cap-section-height",
                    "data-primitive": "cap-section-width",
                    "data-role": "selected-cap",
                    "height": "32",
                    "width": "56",
                    "x": "6",
                    "y": "28"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "stem-width",
                    "data-primitive": "stem-guide",
                    "data-role": "guided-stem",
                    "data-travel-role": "travel-rule",
                    "height": "12.8",
                    "width": "16",
                    "x": "26",
                    "y": "60"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "blade-thickness",
                    "data-location-role": "shoulder-guide",
                    "data-primitive": "contact-blade",
                    "data-role": "offset-contact",
                    "height": "12.8",
                    "width": "1.2",
                    "x": "45",
                    "y": "60"
                  },
                  "children": [],
                  "tag": "rect"
                },
                {
                  "attrs": {
                    "data-dimension-id": "shoulder-offset",
                    "data-role": "shoulder-offset-dimension",
                    "x1": "34",
                    "x2": "45",
                    "y1": "58",
                    "y2": "58"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "datum-b-centre-plane",
                    "stroke-dasharray": "3 2",
                    "x1": "34",
                    "x2": "34",
                    "y1": "24",
                    "y2": "74.8"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "datum-a-mounting-face",
                    "stroke-width": "0.8",
                    "x1": "6",
                    "x2": "62",
                    "y1": "60",
                    "y2": "60"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "cap-width",
                    "data-role": "width-dimension",
                    "x1": "6",
                    "x2": "62",
                    "y1": "25",
                    "y2": "25"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "width-tick",
                    "x1": "6",
                    "x2": "6",
                    "y1": "24",
                    "y2": "26"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "width-tick",
                    "x1": "62",
                    "x2": "62",
                    "y1": "24",
                    "y2": "26"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "cap-height",
                    "data-role": "height-dimension",
                    "x1": "65",
                    "x2": "65",
                    "y1": "28",
                    "y2": "60"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "stem-travel",
                    "data-role": "travel-dimension",
                    "x1": "45",
                    "x2": "45",
                    "y1": "60",
                    "y2": "72.8"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-dimension-id": "key-pitch",
                    "data-role": "pitch-dimension",
                    "x1": "34",
                    "x2": "110.2",
                    "y1": "8",
                    "y2": "8"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "pitch-origin-tick",
                    "x1": "34",
                    "x2": "34",
                    "y1": "6",
                    "y2": "10"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "pitch-next-centre-tick",
                    "x1": "110.2",
                    "x2": "110.2",
                    "y1": "6",
                    "y2": "10"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-role": "adjacent-centre-projection",
                    "stroke-dasharray": "2 2",
                    "x1": "110.2",
                    "x2": "110.2",
                    "y1": "11",
                    "y2": "24"
                  },
                  "children": [],
                  "tag": "line"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-cap-width",
                    "data-role": "width-value",
                    "font-variant-numeric": "tabular-nums",
                    "text-anchor": "middle",
                    "x": "34",
                    "y": "24"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "14.00 ±0.10 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-cap-height",
                    "data-role": "height-value",
                    "font-size": "2.0",
                    "font-variant-numeric": "tabular-nums",
                    "x": "8",
                    "y": "44"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "8.00 +0.10/−0.00 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "dimension-key-pitch",
                    "data-role": "pitch-value",
                    "font-variant-numeric": "tabular-nums",
                    "text-anchor": "middle",
                    "x": "72.1",
                    "y": "6"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "19.05 ±0.05 mm"
                },
                {
                  "attrs": {
                    "data-content-id": "datum-a",
                    "data-role": "datum-label",
                    "text-anchor": "middle",
                    "x": "34",
                    "y": "77.8"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "A"
                },
                {
                  "attrs": {
                    "data-content-id": "datum-b",
                    "data-role": "datum-label",
                    "x": "38",
                    "y": "77.8"
                  },
                  "children": [],
                  "tag": "text",
                  "text": "B"
                }
              ],
              "tag": "g"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-cap-width",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "18"
              },
              "children": [],
              "tag": "text",
              "text": "Cap section width"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-cap-width",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "21"
              },
              "children": [],
              "tag": "text",
              "text": "14.00 ±0.10 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-cap-height",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "26"
              },
              "children": [],
              "tag": "text",
              "text": "Selected cap height above datum A"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-cap-height",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "29"
              },
              "children": [],
              "tag": "text",
              "text": "8.00 +0.10/−0.00 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-stem-width",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "34"
              },
              "children": [],
              "tag": "text",
              "text": "Guided stem width"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-stem-width",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "37"
              },
              "children": [],
              "tag": "text",
              "text": "4.00 ±0.10 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-stem-travel",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "42"
              },
              "children": [],
              "tag": "text",
              "text": "Stem travel to guided stop"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-stem-travel",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "45"
              },
              "children": [],
              "tag": "text",
              "text": "3.20 +0.15/−0.05 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-key-pitch",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "50"
              },
              "children": [],
              "tag": "text",
              "text": "Adjacent key centre pitch"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-key-pitch",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "53"
              },
              "children": [],
              "tag": "text",
              "text": "19.05 ±0.05 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-shoulder-offset",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "58"
              },
              "children": [],
              "tag": "text",
              "text": "Connector shoulder offset from datum B"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-shoulder-offset",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "61"
              },
              "children": [],
              "tag": "text",
              "text": "2.75 +0.08/−0.02 mm"
            },
            {
              "attrs": {
                "data-content-id": "spec-label-blade-thickness",
                "data-role": "spec-label",
                "font-size": "1.6",
                "x": "122",
                "y": "66"
              },
              "children": [],
              "tag": "text",
              "text": "Offset contact blade thickness"
            },
            {
              "attrs": {
                "data-content-id": "spec-value-blade-thickness",
                "data-role": "spec-value",
                "font-family": "monospace",
                "font-size": "2.0",
                "font-variant-numeric": "tabular-nums",
                "text-anchor": "end",
                "x": "174",
                "y": "69"
              },
              "children": [],
              "tag": "text",
              "text": "0.30 ±0.02 mm"
            },
            {
              "attrs": {
                "data-content-id": "selected-variant",
                "data-role": "selected-variant",
                "font-size": "3.4",
                "font-weight": "700",
                "x": "6",
                "y": "84"
              },
              "children": [],
              "tag": "text",
              "text": "Standard / 8 mm cap"
            },
            {
              "attrs": {
                "data-content-id": "fitting-intent",
                "data-role": "fitting-intent",
                "font-size": "2.4",
                "x": "6",
                "y": "90"
              },
              "children": [],
              "tag": "text",
              "text": "Middle cap and nominal travel for the reference stop"
            },
            {
              "attrs": {
                "data-content-id": "inspection-note",
                "data-max-width-mm": "62",
                "data-role": "inspection-note",
                "font-size": "2.3",
                "x": "6",
                "y": "97"
              },
              "children": [
                {
                  "attrs": {
                    "dy": "0",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "Clean datum A before comparison. The extended"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "guided shoulder is intentionally asymmetric; do not"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "mirror it to make the drawing appear balanced. These"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "synthetic values support interface verification only"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "and are not toolmaking instructions or a production"
                },
                {
                  "attrs": {
                    "dy": "3.105",
                    "x": "6"
                  },
                  "children": [],
                  "tag": "tspan",
                  "text": "certification."
                }
              ],
              "tag": "text"
            }
          ],
          "tag": "svg"
        },
        "variant_id": "standard",
        "version": "1.0.0",
        "view_box": "0 0 180 120"
      }
    }
  },
  "version": "1.0.0"
}
;
