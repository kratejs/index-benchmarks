// Emit only measurements. Python compares both observations with this contract.
export function check(track, name, scenario, expected, observed) {
  const tracks = { w: "web", s: "server", t: "tooling" };
  if (observed === undefined || observed === null) observed = "[missing]";
  for (const role of track) {
    if (!(role in tracks)) throw new Error("Invalid role " + role);
    console.log("CHECK " + JSON.stringify({
      track: tracks[role], name, scenario, expected: String(expected), observed: String(observed)
    }));
  }
}
