import type {
  MapDisasterEvent,
  MapHazardReport,
  SafeRouteMapData,
} from "./api";

export interface RouteDestination {
  id: string;
  name: string;
  address: string | null;
  latitude: number;
  longitude: number;
}

export interface RouteCandidate {
  destination: RouteDestination;
  coordinates: [number, number][];
  distanceMeters: number;
  durationSeconds: number;
  riskPenalty: number;
  selectionScore: number;
  steps: Array<{
    distanceMeters: number;
    durationSeconds: number;
    instruction: string;
    maneuver: string;
    location: [number, number];
  }>;
}

export interface RouteScreeningResult {
  selected: RouteCandidate | null;
  checked: number;
  blocked: number;
  eligibleDestinations: number;
  reason: string | null;
}

const HAZARD_REPORT_BUFFER_METERS = 250;
const DISASTER_BOUNDARY_BUFFER_METERS = 200;
const MAX_DESTINATIONS_TO_CHECK = 8;
const MAX_ALTERNATIVES_PER_DESTINATION = 3;
const SOFT_HAZARD_PROXIMITY_METERS = 1500;
const ROUTE_TIMEOUT_MS = 12000;

function haversineMeters(
  lat1: number,
  lon1: number,
  lat2: number,
  lon2: number
): number {
  const toRad = (value: number) => (value * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) *
      Math.cos(toRad(lat2)) *
      Math.sin(dLon / 2) ** 2;
  return 6371000 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function pointToSegmentMeters(
  point: [number, number],
  start: [number, number],
  end: [number, number]
): number {
  const referenceLatitude = (point[0] + start[0] + end[0]) / 3;
  const metersPerDegreeLatitude = 111320;
  const metersPerDegreeLongitude =
    111320 * Math.cos((referenceLatitude * Math.PI) / 180);

  const project = (coordinate: [number, number]) => ({
    x: (coordinate[1] - point[1]) * metersPerDegreeLongitude,
    y: (coordinate[0] - point[0]) * metersPerDegreeLatitude,
  });

  const a = project(start);
  const b = project(end);
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const lengthSquared = dx * dx + dy * dy;
  const t =
    lengthSquared === 0
      ? 0
      : Math.max(0, Math.min(1, -(a.x * dx + a.y * dy) / lengthSquared));
  return Math.hypot(a.x + t * dx, a.y + t * dy);
}

function routeReentersCircleAfterExit(
  coordinates: [number, number][],
  center: [number, number],
  radiusMeters: number
): boolean {
  if (coordinates.length < 2) return false;

  // When the citizen starts inside a mapped danger buffer, allow only the
  // initial outward escape. Any later re-entry is a hard route rejection.
  let leavingInitialDangerArea =
    haversineMeters(
      coordinates[0][0],
      coordinates[0][1],
      center[0],
      center[1]
    ) <= radiusMeters;

  for (let index = 0; index < coordinates.length - 1; index += 1) {
    const start = coordinates[index];
    const end = coordinates[index + 1];
    const endIsInside =
      haversineMeters(end[0], end[1], center[0], center[1]) <= radiusMeters;

    if (leavingInitialDangerArea) {
      if (!endIsInside) leavingInitialDangerArea = false;
      continue;
    }

    if (pointToSegmentMeters(center, start, end) <= radiusMeters) return true;
  }
  return false;
}

function hasHardHazardConflict(
  coordinates: [number, number][],
  disasters: MapDisasterEvent[],
  verifiedHazards: MapHazardReport[]
): boolean {
  for (const event of disasters) {
    // Missing/invalid event boundaries are handled as a global fail-closed
    // condition before routing begins; never silently skip one here.
    if (event.radius_km === null || !Number.isFinite(event.radius_km)) continue;
    if (
      routeReentersCircleAfterExit(
        coordinates,
        [event.latitude, event.longitude],
        event.radius_km * 1000 + DISASTER_BOUNDARY_BUFFER_METERS
      )
    ) {
      return true;
    }
  }

  return verifiedHazards.some((hazard) =>
    routeReentersCircleAfterExit(
      coordinates,
      [hazard.latitude, hazard.longitude],
      HAZARD_REPORT_BUFFER_METERS
    )
  );
}

function severityWeight(severity: string): number {
  switch (severity.toLowerCase()) {
    case "critical": return 4;
    case "high": return 3;
    case "moderate": return 2;
    default: return 1;
  }
}

/**
 * Penalise routes that pass close to verified hazard reports without entering
 * their hard exclusion buffer. This is a relative ranking factor, not a
 * probability of harm or a real-world risk estimate.
 */
function calculateHazardProximityPenalty(
  coordinates: [number, number][],
  hazards: MapHazardReport[]
): number {
  let penalty = 0;
  for (const hazard of hazards) {
    const point: [number, number] = [hazard.latitude, hazard.longitude];
    let closest = Number.POSITIVE_INFINITY;
    for (let index = 0; index < coordinates.length - 1; index += 1) {
      closest = Math.min(
        closest,
        pointToSegmentMeters(point, coordinates[index], coordinates[index + 1])
      );
    }
    const clearance = Math.max(0, closest - HAZARD_REPORT_BUFFER_METERS);
    if (clearance < SOFT_HAZARD_PROXIMITY_METERS) {
      const proximity =
        (SOFT_HAZARD_PROXIMITY_METERS - clearance) /
        SOFT_HAZARD_PROXIMITY_METERS;
      penalty += severityWeight(hazard.severity) * proximity * proximity;
    }
  }
  return penalty;
}

async function fetchRoadRoutes(
  origin: [number, number],
  destination: RouteDestination
): Promise<RouteCandidate[]> {
  const coordinates = `${origin[1]},${origin[0]};${destination.longitude},${destination.latitude}`;
  const url =
    `https://router.project-osrm.org/route/v1/driving/${coordinates}` +
    `?overview=full&geometries=geojson&steps=true&alternatives=${MAX_ALTERNATIVES_PER_DESTINATION}`;

  const response = await fetch(url, { signal: AbortSignal.timeout(ROUTE_TIMEOUT_MS) });
  if (!response.ok) return [];

  const data = (await response.json()) as {
    code?: string;
    routes?: Array<{
      distance: number;
      duration: number;
      geometry?: { coordinates?: [number, number][] };
      legs?: Array<{ steps?: Array<{ distance?: number; duration?: number; name?: string; maneuver?: { type?: string; modifier?: string; location?: [number, number] } }> }>;
    }>;
  };

  if (data.code !== "Ok" || !Array.isArray(data.routes)) return [];

  return data.routes.flatMap((route) => {
    const points = route.geometry?.coordinates;
    if (!points || points.length < 2 || !Number.isFinite(route.distance) || !Number.isFinite(route.duration)) {
      return [];
    }
    return [{
      destination,
      coordinates: points.map(
        ([longitude, latitude]) => [latitude, longitude] as [number, number]
      ),
      distanceMeters: route.distance,
      durationSeconds: route.duration,
      riskPenalty: 0,
      selectionScore: 0,
      steps: (route.legs ?? []).flatMap((leg) => leg.steps ?? []).map((step) => {
        const type = step.maneuver?.type ?? "continue";
        const modifier = step.maneuver?.modifier;
        const street = step.name?.trim();
        const action = type === "arrive" ? "Arrive at your destination" : type === "depart" ? "Start along" : type === "turn" || type === "end of road" ? `Turn ${modifier ?? "ahead"}` : type === "roundabout" || type === "rotary" ? "Enter the roundabout" : type === "merge" ? "Merge" : type === "new name" ? "Continue" : "Continue";
        return {
          distanceMeters: Number(step.distance ?? 0),
          durationSeconds: Number(step.duration ?? 0),
          instruction: street && type !== "arrive" ? `${action} ${street}` : action,
          maneuver: `${type}${modifier ? `-${modifier}` : ""}`,
          location: step.maneuver?.location ? [step.maneuver.location[1], step.maneuver.location[0]] as [number, number] : [0, 0] as [number, number],
        };
      }),
    }];
  });
}

function rankCandidates(
  candidates: RouteCandidate[],
  hazards: MapHazardReport[]
): RouteCandidate[] {
  if (candidates.length === 0) return [];
  const measured = candidates.map((candidate) => ({
    ...candidate,
    riskPenalty: calculateHazardProximityPenalty(candidate.coordinates, hazards),
  }));
  const maxDistance = Math.max(1, ...measured.map((item) => item.distanceMeters));
  const maxDuration = Math.max(1, ...measured.map((item) => item.durationSeconds));
  const maxRisk = Math.max(1, ...measured.map((item) => item.riskPenalty));

  // Hard hazard conflicts are already removed. Rank remaining routes using
  // travel distance (40%), estimated time (35%), and verified-hazard proximity
  // (25%). The score is relative only to this candidate set.
  return measured
    .map((candidate) => ({
      ...candidate,
      selectionScore:
        0.4 * (candidate.distanceMeters / maxDistance) +
        0.35 * (candidate.durationSeconds / maxDuration) +
        0.25 * (candidate.riskPenalty / maxRisk),
    }))
    .sort((a, b) => a.selectionScore - b.selectionScore);
}

/**
 * Generate several road alternatives for several eligible safe locations,
 * hard-reject routes crossing mapped danger buffers, then rank the remaining
 * candidates by distance, estimated time and proximity to verified hazards.
 * This screens available records; it does not certify a route as safe.
 */

function createExitDestinations(
  event: MapDisasterEvent
): RouteDestination[] {
  const directions = [
    { name: "North", bearing: 0 },
    { name: "North-east", bearing: 45 },
    { name: "East", bearing: 90 },
    { name: "South-east", bearing: 135 },
    { name: "South", bearing: 180 },
    { name: "South-west", bearing: 225 },
    { name: "West", bearing: 270 },
    { name: "North-west", bearing: 315 },
  ];

  const distanceMeters = event.radius_km! * 1000 + 2000;
  const angularDistance = distanceMeters / 6371000;
  const latitude1 = event.latitude * Math.PI / 180;
  const longitude1 = event.longitude * Math.PI / 180;

  return directions.map((direction) => {
    const bearing = direction.bearing * Math.PI / 180;

    const latitude2 = Math.asin(
      Math.sin(latitude1) * Math.cos(angularDistance) +
      Math.cos(latitude1) * Math.sin(angularDistance) * Math.cos(bearing)
    );

    const longitude2 = longitude1 + Math.atan2(
      Math.sin(bearing) * Math.sin(angularDistance) * Math.cos(latitude1),
      Math.cos(angularDistance) - Math.sin(latitude1) * Math.sin(latitude2)
    );

    return {
      id: `event-${event.id}-${direction.name}`,
      name: `${direction.name} evacuation exit candidate`,
      address: "Generated beyond the mapped disaster radius",
      latitude: latitude2 * 180 / Math.PI,
      longitude: longitude2 * 180 / Math.PI,
    };
  });
}

export async function findScreenedRoute(
  origin: [number, number],
  mapData: SafeRouteMapData
): Promise<RouteScreeningResult> {
  if (mapData.disasters.length === 0) {
    return {
      selected: null,
      checked: 0,
      blocked: 0,
      eligibleDestinations: 0,
      reason: "No active or monitoring disaster boundaries are available. An evacuation route cannot be generated.",
    };
  }

  if (mapData.disasters.some((event) =>
    event.radius_km === null ||
    !Number.isFinite(event.radius_km) ||
    event.radius_km <= 0
  )) {
    return {
      selected: null,
      checked: 0,
      blocked: 0,
      eligibleDestinations: 0,
      reason: "At least one active or monitoring disaster has no valid mapped radius. Route screening is paused rather than guessing its danger boundary.",
    };
  }

  const containingEvents = mapData.disasters.filter((event) =>
    haversineMeters(
      origin[0],
      origin[1],
      event.latitude,
      event.longitude
    ) <= event.radius_km! * 1000 + DISASTER_BOUNDARY_BUFFER_METERS
  );

  if (containingEvents.length === 0) {
    return {
      selected: null,
      checked: 0,
      blocked: 0,
      eligibleDestinations: 0,
      reason: "Your location is not inside any currently mapped disaster boundary in ResQNet.",
    };
  }

  const destinations = containingEvents
    .flatMap(createExitDestinations)
    .slice(0, MAX_DESTINATIONS_TO_CHECK);

  const responses = await Promise.allSettled(
    destinations.map((destination) => fetchRoadRoutes(origin, destination))
  );

  const routes = responses.flatMap((result) =>
    result.status === "fulfilled" ? result.value : []
  );

  if (routes.length === 0) {
    return {
      selected: null,
      checked: 0,
      blocked: 0,
      eligibleDestinations: destinations.length,
      reason: "The road-routing service did not return candidate exit routes. Check your connection and try again.",
    };
  }

  const eligibleRoutes = routes.filter((route) =>
    !hasHardHazardConflict(
      route.coordinates,
      mapData.disasters,
      mapData.verifiedHazards
    )
  );

  if (eligibleRoutes.length === 0) {
    return {
      selected: null,
      checked: routes.length,
      blocked: routes.length,
      eligibleDestinations: destinations.length,
      reason: "Every returned road alternative intersects a mapped danger buffer. No route is being presented as safe.",
    };
  }

  const ranked = rankCandidates(eligibleRoutes, mapData.verifiedHazards);

  return {
    selected: ranked[0],
    checked: routes.length,
    blocked: routes.length - eligibleRoutes.length,
    eligibleDestinations: destinations.length,
    reason: null,
  };
}
