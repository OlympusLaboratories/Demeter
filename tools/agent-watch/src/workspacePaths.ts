export function isWithin(parent: string, child: string): boolean {
  const normalise = (value: string): string => value.replace(/\/+$/, '');
  const base = normalise(parent);
  const target = normalise(child);
  return target === base || target.startsWith(`${base}/`);
}

export function isInAnyFolder(folders: string[], dir: string | undefined): boolean {
  if (!dir) return false;
  return folders.some((folder) => isWithin(folder, dir));
}

export async function isInWindow(
  folders: string[],
  dir: string | undefined,
  repoOf: (dir: string) => Promise<string | undefined>,
): Promise<boolean> {
  if (!dir) return false;
  if (isInAnyFolder(folders, dir)) return true;
  const repo = await repoOf(dir);
  if (!repo) return false;
  for (const folder of folders) {
    if ((await repoOf(folder)) === repo) return true;
  }
  return false;
}
