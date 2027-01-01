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
  const changed = new Set<Place>();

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
        places.find((entry) => !entry.root && entry.project.slug === slug);
      if (!place) {
        place = { project: { ...own.project, slug, sessions: [] } };
        places.push(place);
      }
      if (!place.root) Object.assign(place, { path: root, root });
      place.project.sessions.push(session);
      changed.add(place).add(own);
    }
  }

  for (const { project } of changed) {
    project.sessions.sort((left, right) => right.mtimeMs - left.mtimeMs);
    await addAgentActivity(project.sessions);
  }
  for (const { project } of places) {
    project.newestMtimeMs = Math.max(0, ...project.sessions.map((session) => session.activityMs));
  }
  const listed = places.filter(({ project }) => project.sessions.length > 0);
  giveEachOwnSlug(listed);
  return listed.sort((left, right) => right.project.newestMtimeMs - left.project.newestMtimeMs);
}

function giveEachOwnSlug(places: Place[]): void {
  const taken = new Set<string>();
  const byPath = [...places].sort((left, right) => (left.path ?? '').localeCompare(right.path ?? '', 'en'));
  for (const { project, path } of byPath) {
    if (path && taken.has(project.slug)) project.slug = path;
    taken.add(project.slug);
  }
}
