#! python3  # noqa: E265

"""Which coordinate system to store captured objects in.

Positions are computed on the ellipsoid and need none. Layers do: the one of
the project is kept, unless it is in degrees or in Web Mercator, where lengths
and areas read on the plane are wrong.
"""

from qgis.core import QgsCoordinateReferenceSystem

#: (west, south, east, north, EPSG code) of the French territories
FRENCH_SYSTEMS = (
    (-5.5, 41.0, 10.0, 51.5, 2154),  # metropolitan France, Lambert-93
    (-63.2, 14.0, -60.5, 18.2, 5490),  # Antilles, RGAF09 UTM 20N
    (-54.7, 2.0, -51.5, 6.0, 2972),  # French Guiana
    (55.0, -21.5, 56.0, -20.8, 2975),  # Reunion
    (44.9, -13.1, 45.4, -12.5, 4471),  # Mayotte
)


def is_suitable(crs: QgsCoordinateReferenceSystem) -> bool:
    """Whether lengths can be read on the plane of this system."""
    return crs.isValid() and not crs.isGeographic() and crs.authid() != "EPSG:3857"


def local_crs(longitude: float, latitude: float) -> QgsCoordinateReferenceSystem:
    """The official system of a French territory, else the UTM zone."""
    for west, south, east, north, code in FRENCH_SYSTEMS:
        if west <= longitude <= east and south <= latitude <= north:
            return QgsCoordinateReferenceSystem(f"EPSG:{code}")
    zone = int((longitude + 180.0) // 6.0) % 60 + 1
    hemisphere = 32600 if latitude >= 0 else 32700
    return QgsCoordinateReferenceSystem(f"EPSG:{hemisphere + zone}")
