import { Song } from "../models/song";
import { Album } from "../models/album";
import { Artist } from "../models/artist";

const songs: Song[] = [
    new Song(1, "Judgement Day", 1, 1, 185)
];

const albums: Album[] = [
    new Album(1, "Brutal Sight of War", 1, songs.filter((s) => s.albumId === 1))
];

export const artists: Artist[] = [
    new Artist(1, "Disfear", albums.filter((a) => a.artistId === 1))
];

export const allSongs = songs;
export const allAlbums = albums;