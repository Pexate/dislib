import { mount } from "svelte";
// @ts-ignore
import App from "./App.svelte";

mount(App, {
  target: document.getElementById("root")!,
});
