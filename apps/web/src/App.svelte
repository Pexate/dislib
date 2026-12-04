<script>
    import Navbar from "./lib/components/Navbar.svelte";
    import { theme } from "./lib/theme.svelte";
    console.log(theme.current);
</script>

<Navbar loggedIn={false} />