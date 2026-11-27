import skillCatalog from "../../shared/skill_catalog.json";

function escapeRegex(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

export function suggestSkills(jobDescription: string): string[] {
  return Object.entries(skillCatalog)
    .filter(([, aliases]) =>
      aliases.some((alias) => {
        const pattern = new RegExp(
          `(?:^|[^\\w])${escapeRegex(alias)}(?=$|[^\\w])`,
          "i",
        );
        return pattern.test(jobDescription);
      }),
    )
    .map(([skill]) => skill);
}