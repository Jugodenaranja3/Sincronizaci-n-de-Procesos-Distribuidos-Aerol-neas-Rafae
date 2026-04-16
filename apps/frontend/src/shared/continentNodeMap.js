/**
 * Map continents to backend nodes.
 * América → NODE_1
 * Europa → NODE_2
 * Asia → NODE_2
 * África → NODE_1
 */

export const continentToNodeMap = {
  "América": "NODE_1",
  "North America": "NODE_1",
  "South America": "NODE_1",
  "Central America": "NODE_1",
  "Europa": "NODE_2",
  "Europe": "NODE_2",
  "Asia": "NODE_2",
  "África": "NODE_1",
  "Africa": "NODE_1",
  "Oceanía": "NODE_2",
  "Oceania": "NODE_2",
};

export function getNodeForContinent(continent) {
  return continentToNodeMap[continent] || "NODE_1"; // Default to NODE_1
}

export function getNodeApiUrl(continent) {
  const node = getNodeForContinent(continent);
  // Map node to internal port (8000, 8001, 8002)
  const portMap = {
    "NODE_1": "http://127.0.0.1:8000",
    "NODE_2": "http://127.0.0.1:8001", 
    "NODE_3": "http://127.0.0.1:8002",
  };
  return portMap[node] || portMap["NODE_1"];
}
