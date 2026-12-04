type Theme = "light" | "dark";

class ThemeStore {
    current = $state<Theme>("dark");

    constructor() {
        this.apply();
    }

    apply() {
        document.documentElement.classList.toggle("dark", this.current === "dark");
    }

    toggle() {
        this.current = this.current === "light" ? "dark" : "light";
        this.apply();
    }

    set(value: Theme) {
        this.current = value;
        this.apply();
    }
}

export const theme = new ThemeStore();