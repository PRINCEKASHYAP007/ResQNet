"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  getCurrentUser,
  getSafeRouteMapData,
  type SafeRouteMapData,
} from "@/lib/api";
import {
  findScreenedRoute,
  type RouteScreeningResult,
} from "@/lib/safe-route";

const SafeRouteMapCanvas = dynamic(
  () => import("@/components/SafeRouteMapCanvas"),
  {
    ssr: false,
    loading: () => <div className="rq-map-loading">Preparing interactive map…</div>,
  }
);

function formatDistance(meters: number): string {
  return meters >= 1000
    ? `${(meters / 1000).toFixed(1)} km`
    : `${Math.round(meters)} m`;
}

function formatDuration(seconds: number): string {
  const minutes = Math.max(1, Math.round(seconds / 60));
  if (minutes < 60) return `About ${minutes} min`;
  const hours = Math.floor(minutes / 60);
  const remaining = minutes % 60;
  return remaining ? `About ${hours} hr ${remaining} min` : `About ${hours} hr`;
}

export default function SafeRouteMapPage() {
  const router = useRouter();
  const [mapData, setMapData] = useState<SafeRouteMapData | null>(null);
  const [origin, setOrigin] = useState<[number, number] | null>(null);
  const [routeOrigin, setRouteOrigin] = useState<[number, number] | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [dataLoading, setDataLoading] = useState(true);
  const [locationLoading, setLocationLoading] = useState(false);
  const [locationAccuracy, setLocationAccuracy] = useState<number | null>(null);
  const [heading, setHeading] = useState<number | null>(null);
  const [locationTimestamp, setLocationTimestamp] = useState<Date | null>(null);
  const watchIdRef = useRef<number | null>(null);
  const lastRouteOriginRef = useRef<[number, number] | null>(null);
  const [routeLoading, setRouteLoading] = useState(false);
  const [pageError, setPageError] = useState("");
  const [locationMessage, setLocationMessage] = useState("");
  const [routeResult, setRouteResult] = useState<RouteScreeningResult | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const requestLocation = useCallback(() => {
    setLocationMessage("");
    setLocationLoading(true);
    if (!navigator.geolocation) {
      setLocationMessage("This browser does not support GPS location. Enable device location services or try a supported browser.");
      setLocationLoading(false);
      return;
    }
    if (watchIdRef.current !== null) navigator.geolocation.clearWatch(watchIdRef.current);
    watchIdRef.current = navigator.geolocation.watchPosition(
      (position) => {
        const next: [number, number] = [position.coords.latitude, position.coords.longitude];
        const previous = lastRouteOriginRef.current;
        const movedMeters = previous ? Math.hypot((next[0] - previous[0]) * 111320, (next[1] - previous[1]) * 111320 * Math.cos(next[0] * Math.PI / 180)) : Infinity;
        // Keep the live marker responsive, but avoid route-service calls for GPS jitter.
        setOrigin((current) => {
          if (!current) return next;
          const moved = Math.hypot((next[0] - current[0]) * 111320, (next[1] - current[1]) * 111320 * Math.cos(next[0] * Math.PI / 180));
          return moved >= 5 ? next : current;
        });
        setRouteOrigin((current) => {
          if (!current) return next;
          const moved = Math.hypot((next[0] - current[0]) * 111320, (next[1] - current[1]) * 111320 * Math.cos(next[0] * Math.PI / 180));
          return moved >= 75 ? next : current;
        });
        setLocationAccuracy(position.coords.accuracy);
        if (position.coords.heading !== null && Number.isFinite(position.coords.heading)) setHeading(position.coords.heading);
        setLocationTimestamp(new Date(position.timestamp));
        setLocationMessage(`Live GPS · ±${Math.round(position.coords.accuracy)} m · ${new Date(position.timestamp).toLocaleTimeString()}`);
        setLocationLoading(false);
        if (!previous || movedMeters >= 35) lastRouteOriginRef.current = next;
      },
      (error) => {
        if (!lastRouteOriginRef.current) {
          if (error.code === error.PERMISSION_DENIED) setLocationMessage("Location permission was denied. Allow location access in browser settings, then retry.");
          else if (error.code === error.TIMEOUT) setLocationMessage("GPS took too long to respond. Move near a window or retry outdoors.");
          else setLocationMessage("Your location could not be detected. Check device location services and try again.");
        } else {
          setLocationMessage("Live GPS signal was interrupted. The last detected position is shown; route guidance may be out of date.");
        }
        setLocationLoading(false);
      },
      { enableHighAccuracy: true, timeout: 20000, maximumAge: 2000 }
    );
  }, []);

  const refreshSafetyData = useCallback(async () => {
    const token = localStorage.getItem("access_token");
    if (!token) {
      router.replace("/login");
      return;
    }

    setDataLoading(true);
    setPageError("");
    try {
      const data = await getSafeRouteMapData(token);
      setMapData(data);
      setLastUpdated(new Date());
    } catch (error) {
      const message =
        error instanceof Error
          ? error.message
          : "ResQNet safety data could not be loaded.";
      setPageError(message);
    } finally {
      setDataLoading(false);
    }
  }, [router]);

  useEffect(() => {
    let active = true;

    async function authoriseAndLoad() {
      const token = localStorage.getItem("access_token");
      if (!token) {
        router.replace("/login");
        return;
      }

      try {
        const user = await getCurrentUser(token);
        if (!active) return;
        if (!["citizen", "coordinator", "admin", "rescuer"].includes(user.role.toLowerCase())) {
          router.replace("/dashboard");
          return;
        }
        setAuthLoading(false);
        await refreshSafetyData();
        if (active) requestLocation();
      } catch {
        localStorage.removeItem("access_token");
        if (active) router.replace("/login");
      }
    }

    authoriseAndLoad();
    return () => {
      active = false;
    };
  }, [router, refreshSafetyData, requestLocation]);

  useEffect(() => () => {
    if (watchIdRef.current !== null && navigator.geolocation) navigator.geolocation.clearWatch(watchIdRef.current);
  }, []);

  // Refresh ResQNet incident records periodically; this is polling, not a guaranteed live emergency feed.
  useEffect(() => {
    const interval = window.setInterval(() => { void refreshSafetyData(); }, 60000);
    return () => window.clearInterval(interval);
  }, [refreshSafetyData]);

  useEffect(() => {
    if (!routeOrigin || !mapData) {
      setRouteResult(null);
      return;
    }

    let active = true;
    setRouteLoading(true);
    setRouteResult(null);

    findScreenedRoute(routeOrigin, mapData)
      .then((result) => {
        if (active) setRouteResult(result);
      })
      .catch(() => {
        if (active) {
          setRouteResult({
            selected: null,
            checked: 0,
            blocked: 0,
            eligibleDestinations: 0,
            reason:
              "The route service is temporarily unavailable. No route is being shown as safe.",
          });
        }
      })
      .finally(() => {
        if (active) setRouteLoading(false);
      });

    return () => {
      active = false;
    };
  }, [routeOrigin, mapData]);

  // If the live GPS position drifts materially away from the screened road line,
  // recalculate from the new position. Poor GPS fixes are not used to trigger reroutes.
  useEffect(() => {
    if (!origin || !routeResult?.selected || locationAccuracy === null || locationAccuracy > 100) return;
    const path = routeResult.selected.coordinates;
    if (path.length === 0) return;
    const nearest = path.reduce((best, point) => {
      const latMeters = (point[0] - origin[0]) * 111320;
      const lonMeters = (point[1] - origin[1]) * 111320 * Math.cos(origin[0] * Math.PI / 180);
      return Math.min(best, Math.hypot(latMeters, lonMeters));
    }, Number.POSITIVE_INFINITY);
    if (nearest > 85) setRouteOrigin(origin);
  }, [origin, routeResult, locationAccuracy]);

  if (authLoading) {
    return (
      <main className="rq-safe-map-auth-loading">
        <span className="rq-map-loader-dot" />
        <p>Opening your ResQNet safety map…</p>
      </main>
    );
  }

  const selectedRoute = routeResult?.selected ?? null;

  return (
    <main className="rq-safe-map-page">
      <header className="rq-safe-map-topbar">
        <div className="rq-map-brand-group">
          <Link href="/dashboard" className="rq-map-back" aria-label="Back to dashboard">
            <span aria-hidden="true">←</span>
          </Link>
          <div>
            <Link href="/dashboard" className="rq-map-brand">ResQNet</Link>
            <p>SAFE ROUTE ASSISTANCE</p>
          </div>
        </div>
        <div className="rq-map-top-actions">
          <span className={`rq-map-data-state ${dataLoading ? "is-loading" : ""}`}>
            <span />
            {dataLoading ? "Updating map data" : "ResQNet data loaded"}
          </span>
          <button
            type="button"
            className="rq-map-refresh"
            onClick={refreshSafetyData}
            disabled={dataLoading}
          >
            <span aria-hidden="true">↻</span> Refresh
          </button>
        </div>
      </header>

      <section className="rq-safe-map-workspace">
        <div className="rq-safe-map-sidebar">
          <div className="rq-map-sidebar-heading">
            <p className="rq-map-eyebrow">YOUR SAFETY VIEW</p>
            <h1>Find a safer way out.</h1>
            <p>
              ResQNet checks available road routes against mapped disaster
              areas and verified hazard reports.
            </p>
          </div>

          <div className="rq-map-location-card">
            <div className="rq-map-card-icon" aria-hidden="true">◎</div>
            <div className="rq-map-location-copy">
              <strong>Your current location</strong>
              <span>{origin ? `${origin[0].toFixed(5)}, ${origin[1].toFixed(5)}` : "Waiting for GPS location"}</span>
              {origin && <small>{locationAccuracy !== null ? `Accuracy ±${Math.round(locationAccuracy)} m` : "GPS accuracy unavailable"}{locationTimestamp ? ` · ${locationTimestamp.toLocaleTimeString()}` : ""}</small>}
            </div>
            <button
              type="button"
              className="rq-map-location-action"
              onClick={requestLocation}
              disabled={locationLoading}
            >
              {locationLoading ? "Locating…" : origin ? "Update" : "Detect"}
            </button>
          </div>

          {locationMessage && (
            <p className="rq-map-inline-message" role="status">{locationMessage}</p>
          )}
          {pageError && (
            <div className="rq-map-alert" role="alert">
              <strong>Safety data unavailable</strong>
              <p>{pageError}</p>
              <button type="button" onClick={refreshSafetyData}>Try again</button>
            </div>
          )}

          <div className="rq-map-route-card">
            <div className="rq-map-route-card-top">
              <span className="rq-map-eyebrow">AUTOMATIC ROUTE CHECK</span>
              <span className="rq-map-route-indicator" />
            </div>

            {!origin ? (
              <div className="rq-map-route-state">
                <h2>Share your location</h2>
                <p>Allow GPS access to check available routes from where you are.</p>
                <button type="button" onClick={requestLocation} disabled={locationLoading}>
                  {locationLoading ? "Detecting location…" : "Use my current location"}
                </button>
              </div>
            ) : routeLoading ? (
              <div className="rq-map-route-state">
                <h2>Checking road routes</h2>
                <p>Comparing available routes with current ResQNet hazard records.</p>
                <span className="rq-map-route-progress"><i /></span>
              </div>
            ) : selectedRoute ? (
              <div className="rq-map-route-state">
                                <span className="rq-map-screened-label">UNVERIFIED EVACUATION ROUTE</span>
                <h2>{selectedRoute.destination.name}</h2>
                <p>
                  Generated exit point beyond the mapped disaster boundary.
                  Follow official emergency instructions.
                </p>
                <div className="rq-map-route-metrics">
                  <div><strong>{formatDistance(selectedRoute.distanceMeters)}</strong><span>Road distance</span></div>
                  <div><strong>{formatDuration(selectedRoute.durationSeconds)}</strong><span>Estimated drive</span></div>
                </div>
                {selectedRoute.steps.length > 0 && <div className="rq-map-navigation-steps"><strong>Route directions</strong>{locationAccuracy !== null && locationAccuracy > 100 ? <p>GPS accuracy is currently too low for dependable live maneuver guidance. Improve your GPS signal before relying on turn instructions.</p> : <><ol>{selectedRoute.steps.slice(0, 8).map((step, index) => <li key={`${index}-${step.instruction}`}><span>{step.instruction}</span><small>{formatDistance(step.distanceMeters)}</small></li>)}</ol><small>Directions are generated from the road-routing service. Follow road signs and emergency instructions.</small></>}</div>}
                <p className="rq-map-route-caption">
                  Selected after comparing {routeResult?.checked ?? 0} road alternatives across {routeResult?.eligibleDestinations ?? 0} eligible destinations. Routes intersecting mapped danger buffers were rejected; remaining options were ranked by hazard proximity, distance and estimated time.
                </p>
              </div>
            ) : (
              <div className="rq-map-route-state">
                <span className="rq-map-no-route-mark" aria-hidden="true">!</span>
                <h2>No screened route available</h2>
                <p>
                  {routeResult?.reason ||
                    "A route could not be checked with the available information."}
                </p>
                <button type="button" onClick={refreshSafetyData} disabled={dataLoading}>
                  Refresh hazard data
                </button>
              </div>
            )}
          </div>

          <div className="rq-map-legend">
            <span className="rq-map-eyebrow">MAP LEGEND</span>
            <div><i className="legend-current" /> Your location</div>
            <div><i className="legend-safe" /> Open ResQNet location</div>
            <div><i className="legend-danger" /> Mapped disaster area</div>
            <div><i className="legend-hazard" /> Verified hazard report</div>
            <div><i className="legend-route" /> Screened route candidate</div>
          </div>

          <div className="rq-map-safety-note">
            <strong>Important safety notice</strong>
            <p>
              A route passing these checks is not a guarantee of safety.
              ResQNet records may be incomplete or delayed; road closures,
              weather and conditions on the ground may change.
            </p>
          </div>

          <div className="rq-map-data-footer">
            {routeResult && <span>{routeResult.checked} alternatives checked · {routeResult.blocked} rejected</span>}
            <span>{mapData?.disasters.length ?? 0} mapped events</span>
            <span>{mapData?.verifiedHazards.length ?? 0} verified reports</span>
            <span>{mapData?.openLocations.length ?? 0} open locations</span>
            {lastUpdated && <small>Updated {lastUpdated.toLocaleTimeString()}</small>}
          </div>
        </div>

        <div className="rq-safe-map-map-area">
          <SafeRouteMapCanvas
            origin={origin}
            disasters={mapData?.disasters ?? []}
            verifiedHazards={mapData?.verifiedHazards ?? []}
            safeLocations={mapData?.openLocations ?? []}
            route={selectedRoute}
            heading={heading}
          />
          <div className="rq-map-map-caption">
            <span className="rq-map-map-caption-dot" />
            Map data and routing are provided by external services and ResQNet records.
          </div>
        </div>
      </section>
    </main>
  );
}
