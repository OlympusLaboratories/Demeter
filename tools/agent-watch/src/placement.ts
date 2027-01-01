import { type ProjectDir, type SessionFile, addAgentActivity } from './discovery';
import { slugForPath } from './paths';

export interface Place {
  project: ProjectDir;
  path?: string;
  root?: string;
}

export async function placeByRepo(
  found: Place[],
  rootOf: (session: SessionFile) => Promise<string | undefined>,
): Promise<Place[]> {
  const places = found.map((place) => ({ ...place, project: { ...place.project, sessions: [] as SessionFile[] } }));
  const joined = new Set<Place>();

  for (const [index, own] of [...places].entries()) {
    for (const session of found[index]?.project.sessions ?? []) {
      const root = await rootOf(session);
      if (!root || root === own.root) {
        own.project.sessions.push(session);
        continue;
      }
      const slug = slugForPath(root);
      let place =
        places.find((entry) => entry.path === root) ??
        places.find((entry) => entry.root === root) ??
        places.find((entry) => entry.project.slug === slug);
      if (!place) {
        place = { project: { ...own.project, slug, sessions: [] } };
        places.push(place);
      }
      if (!place.root) Object.assign(place, { path: root, root });
      place.project.sessions.push(session);
      joined.add(place);
    }
  }

  for (const { project } of joined) {
    project.sessions.sort((left, right) => right.mtimeMs - left.mtimeMs);
    await addAgentActivity(project.sessions);
  }
  for (const { project } of places) {
    project.newestMtimeMs = Math.max(0, ...project.sessions.map((session) => session.activityMs));
  }
  return places
    .filter(({ project }) => project.sessions.length > 0)
    .sort((left, right) => right.project.newestMtimeMs - left.project.newestMtimeMs);
}
