<script>
    import Navbar from "./lib/components/Navbar.svelte";
    import Search from "./lib/components/Search.svelte";
    import { theme } from "./lib/theme.svelte";
    console.log(theme.current);
</script>

<!-- component testing -->
<Navbar loggedIn={false} />
<!-- <Search placeholder="Hello hi" /> -->