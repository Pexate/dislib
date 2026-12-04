type Theme = "light" | "dark";

class ThemeStore {
    current = $state<Theme>("light");

    toggle() {
        this.current = this.current === "light" ? "dark" : "light";
    }
}

export const theme = new ThemeStore();