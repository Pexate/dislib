import { mount } from "svelte";
import "./lib/styles/app.css";
import "./lib/theme.svelte"
import App from "./App.svelte";

mount(App, {
  target: document.getElementById("root")!,
});
