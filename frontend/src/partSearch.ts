export function normalize(value: string) {
  return value.toLowerCase().replace(/[^a-z0-9]/g, "")
}

export function filterParts<T extends { name: string; aliases?: string[]; catalog_name?: string | null }>(
  parts: T[], search: string,
) {
  const query = normalize(search)
  if (!query) return parts
  return parts.filter(part =>
    [part.name, part.catalog_name, ...(part.aliases ?? [])].some(
      name => name && normalize(name).includes(query),
    ),
  )
}
