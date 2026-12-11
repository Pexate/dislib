<script>
    import { Song } from "../models/song";
    import { Album } from "../models/album";
    import { Artist } from "../models/artist";

    let {
        song
    } = $props();
</script>

<p>{song.title}</p>