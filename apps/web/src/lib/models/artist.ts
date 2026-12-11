import { Album } from "./album";

export class Artist {
    constructor(
        public id: number,
        public name: string,
        public albums: Album[]
    ) {
        
    }
}