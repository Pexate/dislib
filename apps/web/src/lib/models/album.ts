import { Song } from "./song";

export class Album {
    constructor(
        public id: number,
        public title: string,
        public artistId: number,
        public songs: Song[]
    ) {

    }

    get totalDuration() {
        return this.songs.map((value) => value.durationSeconds).reduce((s, v) => s + v, 0);
    }
}