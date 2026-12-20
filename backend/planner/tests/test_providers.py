"""Parsers for the live APIs, against responses shaped like their documentation."""
from django.test import SimpleTestCase

from planner.providers.open_meteo import parse_open_meteo, snap
from planner.providers.osrm import parse_osrm
from planner.providers.photon import parse_photon
from planner.types import ProviderError

OSRM_OK = {
    "code": "Ok",
    "routes": [
        {
            "distance": 3218.7,
            "duration": 180.0,
            "geometry": {"type": "LineString", "coordinates": [[-96.80, 32.77], [-96.79, 32.78], [-96.78, 32.79]]},
            "legs": [{"summary": "I 35E, US 75", "annotation": {"duration": [100.0, 80.0]}}],
        }
    ],
}


class OsrmTest(SimpleTestCase):
    def test_parses_points_as_lat_lon_and_segment_durations(self):
        (r,) = parse_osrm(OSRM_OK)
        self.assertEqual(r.points[0], (32.77, -96.80))
        self.assertEqual(r.segment_durations_s, [100.0, 80.0])
        self.assertEqual(r.summary, "I 35E · US 75")

    def test_misaligned_annotations_fall_back_to_none(self):
        data = {**OSRM_OK, "routes": [{**OSRM_OK["routes"][0], "legs": [{"summary": "", "annotation": {"duration": [1.0]}}]}]}
        self.assertIsNone(parse_osrm(data)[0].segment_durations_s)

    def test_no_route_is_a_clear_422(self):
        with self.assertRaises(ProviderError) as ctx:
            parse_osrm({"code": "NoRoute", "message": "Impossible route"})
        self.assertEqual(ctx.exception.status, 422)


class PhotonTest(SimpleTestCase):
    def test_labels_and_dedupes(self):
        feature = {
            "geometry": {"type": "Point", "coordinates": [-96.797, 32.7767]},
            "properties": {"name": "Dallas", "state": "Texas", "countrycode": "US"},
        }
        places = parse_photon({"features": [feature, feature]})
        self.assertEqual(len(places), 1)
        self.assertEqual(places[0].label, "Dallas, Texas, US")
        self.assertEqual((places[0].lat, places[0].lon), (32.7767, -96.797))


def om_item(rain, showers=None):
    hourly = {
        "time": [1766304000, 1766307600],
        "wind_speed_10m": [12.0, None],
        "wind_gusts_10m": [20.0, 25.0],
        "rain": rain,
        "snowfall": [0.0, 0.4],
        "temperature_2m": [30.0, 31.0],
    }
    if showers is not None:
        hourly["showers"] = showers
    return {"latitude": 32.75, "longitude": -96.8, "hourly": hourly}


class OpenMeteoTest(SimpleTestCase):
    def test_single_location_object(self):
        (s,) = parse_open_meteo(om_item([0.1, 0.2], [0.05, 0.0]), expected=1)
        self.assertEqual(s.rain_in, [0.15000000000000002, 0.2])
        self.assertEqual(s.wind_mph, [12.0, 0.0])  # nulls become 0
        self.assertEqual(s.snow_in, [0.0, 0.4])

    def test_multi_location_list(self):
        out = parse_open_meteo([om_item([0, 0]), om_item([0, 1])], expected=2)
        self.assertEqual(len(out), 2)

    def test_count_mismatch_is_an_error(self):
        with self.assertRaises(ProviderError):
            parse_open_meteo([om_item([0, 0])], expected=2)

    def test_error_body(self):
        with self.assertRaises(ProviderError):
            parse_open_meteo({"error": True, "reason": "bad"}, expected=1)

    def test_snap_to_grid(self):
        self.assertEqual(snap((32.7767, -96.797)), (32.8, -96.8))


from planner.providers.geocoders import FallbackGeocoder, parse_open_meteo_geocoding  # noqa: E402
from planner.types import Place  # noqa: E402

OM_GEO = {
    "results": [
        {"name": "Dallas", "latitude": 44.92, "longitude": -123.31, "admin1": "Oregon", "country_code": "US"},
        {"name": "Dallas", "latitude": 32.78, "longitude": -96.81, "admin1": "Texas", "country_code": "US"},
    ]
}


class OpenMeteoGeocodingTest(SimpleTestCase):
    def test_labels(self):
        places = parse_open_meteo_geocoding(OM_GEO)
        self.assertEqual(places[0].label, "Dallas, Oregon, US")

    def test_state_hint_picks_the_right_match(self):
        self.assertEqual(parse_open_meteo_geocoding(OM_GEO, "TX")[0].label, "Dallas, Texas, US")
        self.assertEqual(parse_open_meteo_geocoding(OM_GEO, "Texas")[0].label, "Dallas, Texas, US")

    def test_no_match(self):
        self.assertEqual(parse_open_meteo_geocoding({"generationtime_ms": 0.1}), [])


class Fixed:
    def __init__(self, result):
        self.result = result

    def search(self, query, limit=5):
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class FallbackGeocoderTest(SimpleTestCase):
    place = Place("Dallas, Texas, US", 32.78, -96.81)

    def test_first_answer_wins(self):
        self.assertEqual(FallbackGeocoder([Fixed([self.place]), Fixed(ProviderError("x"))]).search("d"), [self.place])

    def test_falls_back_when_first_fails_or_finds_nothing(self):
        self.assertEqual(FallbackGeocoder([Fixed(ProviderError("down")), Fixed([self.place])]).search("d"), [self.place])
        self.assertEqual(FallbackGeocoder([Fixed([]), Fixed([self.place])]).search("d"), [self.place])

    def test_typo_gives_no_results_not_an_error(self):
        self.assertEqual(FallbackGeocoder([Fixed([]), Fixed(ProviderError("down"))]).search("dallus"), [])

    def test_all_down_is_an_error(self):
        with self.assertRaises(ProviderError):
            FallbackGeocoder([Fixed(ProviderError("a")), Fixed(ProviderError("b"))]).search("d")
