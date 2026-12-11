<script>
    import Navbar from "./lib/components/Navbar.svelte";
    import Search from "./lib/components/Search.svelte";
    import MediaView from "./lib/components/MediaView.svelte";
    import { theme } from "./lib/theme.svelte";

    import { allSongs } from "./lib/data/testData";

    console.log(theme.current);
</script>

<!-- component testing -->
<Navbar loggedIn={false} />
<!-- <Search placeholder="Hello hi" /> -->
<MediaView song={allSongs[0]}/>