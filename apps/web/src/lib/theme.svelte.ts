type Theme = "light" | "dark";

class ThemeStore {
    current = $state<Theme>("dark");

    toggle() {
        this.current = this.current === "light" ? "dark" : "light";
    }
}

export const theme = new ThemeStore();