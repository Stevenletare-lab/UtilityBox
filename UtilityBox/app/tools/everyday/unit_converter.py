from __future__ import annotations

from decimal import Decimal, InvalidOperation

from ...core.tool_api import ItemResult, Param, Table, ToolContext, ToolError, ToolResult, ToolSpec

# factor = how many base units in one of this unit (Decimal strings keep results exact)
UNITS: dict[str, dict[str, str]] = {
    "Length": {"Millimeter (mm)": "0.001", "Centimeter (cm)": "0.01", "Meter (m)": "1", "Kilometer (km)": "1000",
               "Inch (in)": "0.0254", "Foot (ft)": "0.3048", "Yard (yd)": "0.9144", "Mile (mi)": "1609.344"},
    "Weight": {"Milligram (mg)": "0.000001", "Gram (g)": "0.001", "Kilogram (kg)": "1", "Tonne (t)": "1000",
               "Ounce (oz)": "0.028349523125", "Pound (lb)": "0.45359237"},
    "Area": {"Square millimeter (mm²)": "0.000001", "Square centimeter (cm²)": "0.0001", "Square meter (m²)": "1",
             "Hectare (ha)": "10000", "Square kilometer (km²)": "1000000", "Square inch (in²)": "0.00064516",
             "Square foot (ft²)": "0.09290304", "Acre": "4046.8564224", "Square mile (mi²)": "2589988.110336"},
    "Volume": {"Milliliter (mL)": "0.001", "Liter (L)": "1", "Cubic meter (m³)": "1000",
               "Teaspoon (US tsp)": "0.00492892159375", "Tablespoon (US tbsp)": "0.01478676478125",
               "Fluid ounce (US fl oz)": "0.0295735295625", "Cup (US)": "0.2365882365", "Pint (US)": "0.473176473",
               "Gallon (US)": "3.785411784"},
    "Data size (decimal, SI)": {"Bit": "0.125", "Byte (B)": "1", "Kilobyte (KB = 1000 B)": "1000",
                                "Megabyte (MB = 1000² B)": "1000000", "Gigabyte (GB = 1000³ B)": "1000000000",
                                "Terabyte (TB = 1000⁴ B)": "1000000000000"},
    "Data size (binary, IEC)": {"Bit": "0.125", "Byte (B)": "1", "Kibibyte (KiB = 1024 B)": "1024",
                                "Mebibyte (MiB = 1024² B)": "1048576", "Gibibyte (GiB = 1024³ B)": "1073741824",
                                "Tebibyte (TiB = 1024⁴ B)": "1099511627776"},
}
TEMP = ["Celsius (°C)", "Fahrenheit (°F)", "Kelvin (K)"]
CATEGORIES = [*UNITS, "Temperature"]
UNIT_CHOICES = {**{c: list(u) for c, u in UNITS.items()}, "Temperature": TEMP}


def _to_c(v: Decimal, u: str) -> Decimal:
    if u.startswith("Celsius"):
        return v
    if u.startswith("Fahrenheit"):
        return (v - 32) * Decimal(5) / Decimal(9)
    return v - Decimal("273.15")


def _from_c(c: Decimal, u: str) -> Decimal:
    if u.startswith("Celsius"):
        return c
    if u.startswith("Fahrenheit"):
        return c * Decimal(9) / Decimal(5) + 32
    return c + Decimal("273.15")


def convert(value: Decimal, category: str, src: str, dst: str) -> Decimal:
    if category == "Temperature":
        c = _to_c(value, src)
        if c < Decimal("-273.15"):
            raise ToolError("That is below absolute zero.")
        return _from_c(c, dst)
    table = UNITS[category]
    return value * Decimal(table[src]) / Decimal(table[dst])


def fmt(d: Decimal) -> str:
    if d == 0:
        return "0"
    a = abs(d)
    if a >= Decimal("1e12") or a < Decimal("1e-6"):
        return f"{d:.6e}"
    s = f"{d:.8f}".rstrip("0").rstrip(".")
    return s or "0"


def run(p: dict, ctx: ToolContext) -> ToolResult:
    cat = p["category"]
    raw = (p["value"] or "").strip().replace(",", ".")
    try:
        v = Decimal(raw)
        if not v.is_finite():
            raise InvalidOperation
    except InvalidOperation:
        raise ToolError(f"'{p['value']}' is not a valid number.")
    src, dst = p["from_unit"], p["to_unit"]
    if src not in UNIT_CHOICES[cat] or dst not in UNIT_CHOICES[cat]:
        raise ToolError("Choose units from the selected category.")
    if cat != "Temperature" and v < 0 and cat in ("Area", "Volume", "Weight") :
        raise ToolError("This quantity cannot be negative.")
    main = convert(v, cat, src, dst)
    rows = [[u, fmt(convert(v, cat, src, u))] for u in UNIT_CHOICES[cat]]
    text = f"{fmt(v)} {src} = {fmt(main)} {dst}"
    return ToolResult(items=[ItemResult("Result", True, text)], message=text, text=text,
                      tables=[Table(f"{fmt(v)} {src} in other units", ["Unit", "Value"], rows)])


SPEC = ToolSpec(
    id="unit-converter", name="Unit Converter", category="Everyday", icon="ruler",
    description="Length, weight, temperature, area, volume and data sizes. Decimal (KB) and binary (KiB) kept apart.",
    keywords=("unit", "convert", "length", "weight", "temperature", "area", "volume", "data", "kb", "kib",
              "celsius", "fahrenheit", "miles", "kilometers", "pounds"),
    run=run, run_label="Convert",
    params=[
        Param("category", "Category", "choice", "Length", choices=CATEGORIES),
        Param("value", "Value", "text", "1"),
        Param("from_unit", "From", "choice", "Meter (m)", choices=UNIT_CHOICES, parent="category"),
        Param("to_unit", "To", "choice", "Foot (ft)", choices=UNIT_CHOICES, parent="category"),
    ],
)
