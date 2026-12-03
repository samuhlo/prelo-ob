// Resolves the example recipe with the plugin's own code, for scripts/build_example.py.
// Input on stdin: { unit, recipe (parsed YAML or null), notes: [{ path, frontmatter, title }] }.
import { autoBook, parseRecipe, recipeBook } from "../plugin/src/recipe";

let input = "";
process.stdin.on("data", chunk => { input += chunk; });
process.stdin.on("end", () => {
  const { unit, recipe, notes } = JSON.parse(input);
  const titles = new Map<string, string>(notes.map((n: { path: string; title: string }) => [n.path, n.title]));
  const book = recipe ? recipeBook(parseRecipe(JSON.stringify(recipe), JSON.parse), unit, notes) : autoBook(unit, notes, path => titles.get(path) ?? path);
  process.stdout.write(JSON.stringify(book));
});
