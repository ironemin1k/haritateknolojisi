#pragma once
#include "wild.h"
namespace coast {
struct Part {
    unique_ptr<MappedFile> file;
    Json db;
    template <class T> const T* at(const Json& range) const { return reinterpret_cast<const T*>(file->data + size_t(range.at(0))); }
};
inline Part openPart(const string& name) {
    Part p;
    ifstream(name + ".json") >> p.db;
    p.file = make_unique<MappedFile>(name + ".bin");
    return p;
}
} // namespace coast
